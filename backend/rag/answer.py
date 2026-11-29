"""Ghép các bước RAG thành một hàm: answer_question().

Kết quả luôn là một `Answer` với `kind` là một trong:
    "rag"        trả lời từ tài liệu (có nguồn trích dẫn)
    "videos"     câu hỏi lịch sử nhưng tài liệu không có -> gợi ý video YouTube
                 (cổng chặn, HOẶC cổng cho qua nhưng LLM đọc tài liệu xong báo không có thông tin)
    "off_topic"  câu hỏi ngoài môn Lịch sử -> từ chối lịch sự
    "error"      lỗi hạ tầng (hết quota, mất mạng) -> báo người dùng thử lại
"""
import logging
import os
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from backend.rag import llm, relevance, youtube
from backend.rag.nlu import alias_note, analyze_query
from backend.rag.scope import is_unverified
from backend.rag.store import KnowledgeBase

log = logging.getLogger(__name__)

MAX_CONTEXT_DOCS = 3     # số đoạn cha tối đa đưa vào prompt
HISTORY_CHARS = 600      # cắt bớt mỗi tin nhắn cũ khi đưa vào prompt

OFF_TOPIC_MESSAGE = (
    "Câu hỏi này nằm ngoài phạm vi lịch sử của trợ lý Sử Việt. "
    "Bạn hãy hỏi về sự kiện, nhân vật, triều đại hoặc giai đoạn lịch sử nhé."
)
TEMPORARY_ERROR = (
    "Chưa {what} lúc này (có thể do hết hạn mức API hoặc lỗi kết nối). Vui lòng thử lại sau ít phút."
)


@dataclass
class Turn:
    role: str      # "user" | "assistant"
    content: str


@dataclass
class Answer:
    kind: str
    text: str
    sources: list[str] = field(default_factory=list)
    videos: list[dict[str, str]] = field(default_factory=list)
    time_hint: Optional[dict[str, Any]] = None
    question_used: str = ""   # câu hỏi đã được viết lại (nếu là câu hỏi nối tiếp)
    unverified: bool = False  # có dùng ghi chú video CHƯA được giáo viên kiểm duyệt
    debug: dict[str, Any] = field(default_factory=dict)


# ============================================================ nguồn trích dẫn
def _page_ranges(pages: set[int]) -> str:
    """{1, 2, 3, 7} -> "1–3, 7"."""
    ordered = sorted(pages)
    parts: list[str] = []
    start = prev = ordered[0]
    for page in ordered[1:] + [None]:
        if page is not None and page == prev + 1:
            prev = page
            continue
        parts.append(str(start) if start == prev else f"{start}–{prev}")
        if page is not None:
            start = prev = page
    return ", ".join(parts)


UNVERIFIED_LABEL = "chưa được giáo viên kiểm duyệt"


def format_sources(metadatas: list[dict[str, Any]]) -> list[str]:
    """Gộp nguồn theo file, giữ thứ tự xuất hiện:
        PDF   -> "a.pdf (trang 1, 3–4)"
        video -> "Video: Ngô Quyền và trận Bạch Đằng (phút 03:20, 07:45) – chưa được giáo viên kiểm duyệt"
    """
    pdfs: dict[str, set[int]] = {}
    videos: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for meta in metadatas:
        source = meta.get("source") or meta.get("file_path")
        if not source:
            continue
        if meta.get("source_type") == "video":
            entry = videos.setdefault(str(source), {"times": [], "unverified": False})
            if meta.get("start") and meta["start"] not in entry["times"]:
                entry["times"].append(meta["start"])
            entry["unverified"] |= is_unverified(meta)
            key = "v:" + str(source)
        else:
            name = os.path.basename(str(source).replace("\\", "/"))
            pages = pdfs.setdefault(name, set())
            if isinstance(meta.get("page"), int):
                pages.add(meta["page"] + 1)  # PyPDFLoader đánh số trang từ 0
            key = "p:" + name
        if key not in order:
            order.append(key)

    out = []
    for key in order:
        name = key[2:]
        if key.startswith("p:"):
            out.append(f"{name} (trang {_page_ranges(pdfs[name])})" if pdfs[name] else name)
            continue
        entry = videos[name]
        label = name + (f" (phút {', '.join(sorted(entry['times']))})" if entry["times"] else "")
        out.append(label + (f" – {UNVERIFIED_LABEL}" if entry["unverified"] else ""))
    return out


def dedupe_documents(documents: list) -> list:
    """Bỏ đoạn trùng nội dung (vd. cùng một file bị nạp hai lần trong hai kho)."""
    seen: set[str] = set()
    unique = []
    for doc in documents:
        key = " ".join(str(getattr(doc, "page_content", "")).split())
        if key and key not in seen:
            seen.add(key)
            unique.append(doc)
    return unique


# ============================================================ prompt
def _history_block(history: list[Turn]) -> str:
    if not history:
        return ""
    lines = []
    for turn in history:
        who = "Học sinh" if turn.role == "user" else "Trợ lý"
        text = " ".join(turn.content.split())
        lines.append(f"{who}: {text[:HISTORY_CHARS]}")
    return "\n".join(lines)


_CONDENSE_PROMPT = """Dưới đây là đoạn hội thoại giữa học sinh và trợ lý môn Lịch sử, và câu hỏi MỚI của học sinh.
Hãy viết lại câu hỏi mới thành MỘT câu hỏi độc lập, hiểu được mà không cần đọc hội thoại:
thay các từ như "ông ấy", "bà ấy", "sự kiện đó", "triều đại này", "còn ... thì sao" bằng tên cụ thể.
Nếu câu hỏi mới đã tự đầy đủ nghĩa thì giữ nguyên. Không trả lời câu hỏi.

HỘI THOẠI:
@@HISTORY@@

CÂU HỎI MỚI: @@QUESTION@@

Chỉ trả về câu hỏi đã viết lại, không thêm gì khác."""


def condense_question(question: str, history: list[Turn]) -> str:
    """Câu hỏi nối tiếp -> câu hỏi độc lập (để tìm kiếm đúng). Lỗi LLM -> giữ câu gốc."""
    if not history:
        return question
    prompt = _CONDENSE_PROMPT.replace("@@HISTORY@@", _history_block(history)).replace("@@QUESTION@@", question)
    try:
        rewritten = " ".join(llm.generate_text(prompt, temperature=0, fast=True).split()).strip(' "')
    except Exception as exc:  # noqa: BLE001
        log.warning("Không viết lại được câu hỏi nối tiếp: %s", exc)
        return question
    # Phòng LLM trả lời luôn thay vì viết lại câu hỏi.
    return rewritten if 0 < len(rewritten) <= max(300, 3 * len(question)) else question


# LLM trả về đúng mã này khi tài liệu không chứa câu trả lời -> chuyển sang nhánh gợi ý video.
NOT_IN_DOCUMENTS = "KHONG_CO_TRONG_TAI_LIEU"

ANSWER_RULES = [
    "Chỉ dùng thông tin có trong tài liệu; không tự bịa ngày tháng, sự kiện hay dữ kiện.",
    f"Nếu tài liệu KHÔNG có thông tin để trả lời câu hỏi, chỉ trả về đúng một dòng: {NOT_IN_DOCUMENTS}. "
    "Nếu tài liệu chỉ có một phần, hãy trả lời phần có được và nói rõ phần còn thiếu.",
    "Trả lời thẳng vào câu hỏi bằng tiếng Việt: không chào hỏi, không giới thiệu bản thân, "
    "không nhắc lại câu hỏi.",
    "Độ dài vừa phải: câu hỏi đơn giản trả lời trong vài câu; chỉ trình bày dài khi câu hỏi yêu cầu "
    "giải thích, so sánh hoặc phân tích.",
    "Viết văn bản thuần, KHÔNG dùng Markdown (không **, #, ---, bảng) và không dùng emoji. "
    "Khi liệt kê, mỗi ý một dòng, bắt đầu bằng \"- \".",
    "Không nhắc tới \"Tài liệu 1/2/3\" hay \"theo tài liệu được cung cấp\": nguồn trích dẫn được hiển thị riêng.",
]


def build_answer_prompt(question: str, context: str, note: str = "",
                        history: Optional[list[Turn]] = None, learner_note: str = "") -> str:
    rules = list(ANSWER_RULES)
    if note:
        rules.append(note)
    if learner_note:
        rules.append(learner_note)
    parts = ["Bạn là trợ lý học tập môn Lịch sử, trả lời câu hỏi của học sinh dựa trên tài liệu bên dưới.", "",
             "Quy tắc:", *[f"- {r}" for r in rules], ""]
    if history:
        parts += ["HỘI THOẠI TRƯỚC ĐÓ (chỉ để hiểu ngữ cảnh, không phải nguồn dữ kiện):", _history_block(history), ""]
    parts += ["NỘI DUNG TÀI LIỆU:", context, "", "CÂU HỎI:", question, "", "CÂU TRẢ LỜI:"]
    return "\n".join(parts)


_EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]\uFE0F?")


def to_plain_text(text: str) -> str:
    """Bỏ ký hiệu Markdown mà LLM vẫn có thể dùng, vì ô chat hiển thị chữ thuần.

    "**đậm**" -> "đậm";  "### Tiêu đề" -> "Tiêu đề";  dòng "---" bị bỏ;
    "* ý" / "- ý" -> "• ý"  (ý lồng bên trong -> "   – ý");  bỏ emoji.
    """
    lines = []
    for line in str(text).replace("\r\n", "\n").split("\n"):
        if re.fullmatch(r"\s*([-*_]\s*){3,}", line):
            continue  # đường kẻ ngang
        line = re.sub(r"^\s*#{1,6}\s+", "", line)  # tiêu đề
        bullet = re.match(r"^(\s*)[*+-]\s+", line)
        if bullet:
            marker = "   – " if len(bullet.group(1).expandtabs(4)) >= 2 else "• "
            line = marker + line[bullet.end():]
        line = re.sub(r"(\*\*|__)(.+?)\1", r"\2", line)          # **đậm**, __đậm__
        line = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", line)  # *nghiêng*
        line = re.sub(r"`([^`]+)`", r"\1", line)
        line = _EMOJI.sub("", line)
        lines.append(line.rstrip() if bullet else line.strip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


# Phòng khi LLM không dùng mã mà viết thành câu: chỉ xét câu trả lời NGẮN, để không bỏ nhầm
# câu trả lời dài có một đoạn ghi chú "tài liệu không nêu rõ ...".
_ABSTAIN_PHRASES = ("không đủ thông tin", "không có thông tin", "không đề cập", "không nhắc đến",
                    "không tìm thấy thông tin", "không cung cấp thông tin", "chưa có thông tin")
_ABSTAIN_MAX_CHARS = 220


def is_not_in_documents(text: str) -> bool:
    """LLM có đang nói "tài liệu không có câu trả lời" không?"""
    cleaned = " ".join(str(text).split())
    if NOT_IN_DOCUMENTS in cleaned:
        return True
    lowered = cleaned.lower()
    return len(cleaned) <= _ABSTAIN_MAX_CHARS and any(p in lowered for p in _ABSTAIN_PHRASES)


# ============================================================ các nhánh trả lời
def generate_answer(question: str, documents: list, note: str = "", history: Optional[list[Turn]] = None,
                    learner_note: str = "") -> Answer:
    """Sinh câu trả lời từ các đoạn cha đã truy xuất."""
    selected = dedupe_documents(documents)[:MAX_CONTEXT_DOCS]
    unverified = any(is_unverified(getattr(doc, "metadata", {})) for doc in selected)
    context = "\n\n".join(
        f"[Tài liệu {i}{' – tóm tắt video CHƯA KIỂM DUYỆT' if is_unverified(getattr(doc, 'metadata', {})) else ''}]"
        f"\n{doc.page_content}"
        for i, doc in enumerate(selected, 1) if getattr(doc, "page_content", "")
    )
    if unverified:
        note = (note + " " if note else "") + (
            "Đoạn đánh dấu CHƯA KIỂM DUYỆT là tóm tắt video chưa được giáo viên duyệt: nếu dùng thông tin "
            "từ đoạn đó, hãy nói ngắn gọn ở đầu câu trả lời rằng thông tin lấy từ video chưa được kiểm duyệt.")
    if not context.strip():
        return Answer("rag", "Chưa tìm thấy đoạn tài liệu đủ phù hợp để trả lời câu hỏi này. "
                             "Bạn hãy thử diễn đạt cụ thể hơn.")
    sources = format_sources([getattr(doc, "metadata", {}) or {} for doc in selected])
    try:
        text = llm.generate_text(build_answer_prompt(question, context, note, history, learner_note), temperature=0.2)
    except Exception as exc:  # noqa: BLE001
        log.warning("Lỗi khi gọi LLM sinh câu trả lời: %s", exc)
        return Answer("error", "Đã tìm thấy tài liệu liên quan nhưng chưa thể tạo câu trả lời. Vui lòng thử lại sau.",
                      sources=sources, debug={"error": str(exc)})
    if is_not_in_documents(text):
        return Answer("not_found", "", debug={"llm_reply": str(text)[:300]})
    return Answer("rag", to_plain_text(text), sources=sources, unverified=unverified)


def answer_without_documents(question: str) -> Answer:
    """Tài liệu không có câu trả lời: gợi ý video nếu là câu hỏi lịch sử, ngược lại từ chối.

    Được gọi trong hai trường hợp: cổng liên quan chặn câu hỏi, hoặc cổng cho qua nhưng
    LLM đọc tài liệu xong báo không có thông tin (mã NOT_IN_DOCUMENTS).
    """
    try:
        on_topic = relevance.is_history_question(question, raise_on_error=True)
    except Exception as exc:  # noqa: BLE001
        return Answer("error", TEMPORARY_ERROR.format(what="kiểm tra được chủ đề câu hỏi"), debug={"error": str(exc)})
    if not on_topic:
        return Answer("off_topic", OFF_TOPIC_MESSAGE)
    try:
        videos = youtube.search_videos(question)
    except Exception as exc:  # noqa: BLE001
        log.warning("Không tìm được video YouTube: %s", exc)
        return Answer("videos", "Tài liệu hiện có chưa đề cập nội dung này, và hiện chưa tìm được video YouTube. "
                                "Vui lòng thử lại sau.")
    if not videos:
        return Answer("videos", "Tài liệu hiện có chưa đề cập nội dung này và cũng chưa tìm thấy video phù hợp. "
                                "Bạn có thể thử diễn đạt câu hỏi theo cách khác.")
    return Answer("videos", "Tài liệu hiện có chưa đề cập nội dung này. "
                            "Dưới đây là một số video YouTube có thể giúp bạn tìm hiểu thêm.", videos=videos)


# ============================================================ điểm vào
def answer_question(kb: KnowledgeBase, question: str, owner_id: Optional[str] = None,
                    history: Optional[list[Turn]] = None, learner_note: str = "",
                    video_ids: Iterable[str] = ()) -> Answer:
    """Trả lời một câu hỏi.

    owner_id     : chỉ dùng kho chung + kho riêng của người này.
    history      : các lượt hội thoại trước (cũ -> mới) để hiểu câu hỏi nối tiếp.
    learner_note : ghi chú cá nhân hóa (vd. chủ đề học sinh hay sai) đưa vào prompt.
    video_ids    : ghi chú video CHƯA duyệt mà người này đã yêu cầu (họ được dùng, có gắn nhãn).
    """
    question = str(question).strip()
    if not question:
        return Answer("rag", "Bạn hãy nhập câu hỏi trước nhé.")

    history = history or []
    standalone = condense_question(question, history)
    analysis = analyze_query(standalone)

    # Ưu tiên nguồn ĐÃ KIỂM DUYỆT: thử trả lời chỉ bằng chúng trước; nếu không được
    # mới dùng thêm ghi chú video chưa duyệt của chính người hỏi.
    result: Optional[Answer] = None
    reason, signals = "", {}
    try:
        children = kb.search(analysis.expanded, owner_id, video_ids=video_ids)
        verified = [c for c in children if not is_unverified(getattr(c[0], "metadata", {}))]
        pools = [verified, children] if len(verified) < len(children) else [children]

        for pool in pools:
            signals = relevance.gate_signals(pool, standalone, analysis)
            relevant, reason = relevance.decide(signals, standalone, raise_on_error=True)
            log.info("RAG | câu hỏi=%r | dùng=%r | alias=%s | distance=%.3f | trùng=%s | %s (%s)",
                     question, standalone, [g.canonical for g in analysis.groups], signals["best_distance"],
                     signals["matched_words"], "liên quan" if relevant else "không liên quan", reason)
            if not relevant:
                continue
            result = generate_answer(standalone, kb.parents_of(pool), note=alias_note(analysis.groups),
                                     history=history, learner_note=learner_note)
            if result.kind != "not_found":
                break
            # Cổng cho qua nhưng LLM đọc xong báo tài liệu không có câu trả lời -> thử nguồn tiếp theo.
            result, reason = None, "not_in_documents"
    except Exception as exc:  # noqa: BLE001
        # Lỗi hạ tầng khác với "câu hỏi ngoài tài liệu": không đẩy sang YouTube.
        log.warning("Lỗi truy xuất tài liệu: %s", exc)
        return Answer("error", TEMPORARY_ERROR.format(what="truy xuất được tài liệu"), question_used=standalone,
                      debug={"error": str(exc)})

    if result is None:
        result = answer_without_documents(standalone)

    result.question_used = standalone
    result.time_hint = analysis.time_hint.as_dict() or None
    result.debug.update({"reason": reason, "signals": signals})
    return result
