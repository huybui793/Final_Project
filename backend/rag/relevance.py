"""Cổng liên quan: quyết định câu hỏi có được trả lời bằng tài liệu hay không.

Mục tiêu: không để LLM "bịa" câu trả lời cho câu hỏi tài liệu không nói tới,
và không trả lời câu hỏi ngoài môn Lịch sử ("Cách nấu phở bò?").

Thứ tự kiểm tra trong decide() (dừng ở bước đầu tiên có kết luận):
    1. Câu hỏi không có từ đặc trưng nào (chỉ toàn "là", "gì", ...)  -> chặn
    2. Đoạn gần nhất vẫn quá xa (distance > MAX_DISTANCE)           -> chặn
    3. Không đủ từ khóa trùng VÀ không có alias nào khớp            -> chặn
    4. Gần + đủ từ khóa (vùng chắc chắn)                             -> cho qua, không tốn lượt LLM
    5. Còn lại (vùng xám, hoặc chỉ qua nhờ alias)                    -> hỏi LLM "có phải câu hỏi lịch sử?"

Các ngưỡng được chọn bằng công cụ đánh giá trong eval/ (xem eval/README.md).
"""
import logging
import re
from typing import Any, Optional

from backend.config import settings
from backend.rag import llm
from backend.rag.nlu import QueryAnalysis, alias_hits_in_text, fold

log = logging.getLogger(__name__)

MAX_DISTANCE = 0.75       # xa hơn ngưỡng này: coi như tài liệu không nói tới
CONFIDENT_DISTANCE = 0.62  # gần hơn ngưỡng này + đủ từ khóa: tin ngay
MIN_MATCHED_WORDS = 2     # số từ đặc trưng của câu hỏi phải xuất hiện trong đoạn tìm được
GATE_TOP_K = 2            # số đoạn gần nhất dùng để đếm từ khóa trùng

# Từ phổ biến, không giúp xác định chủ đề câu hỏi.
STOP_WORDS = {
    "và", "là", "của", "có", "cho", "trong", "một", "những", "các", "được", "với", "từ", "đến",
    "khi", "thì", "mà", "này", "đó", "theo", "vì", "do", "về", "tại", "sau", "trước", "nào",
    "như", "sao", "thế", "cách", "viết", "làm", "sử", "dụng", "ứng", "bằng", "tài", "liệu",
    "năm", "không", "phải", "hay", "hoặc", "để", "ra", "đang", "đã", "sẽ", "bao", "nhiêu",
    "ai", "gì", "the", "and", "how", "what", "is", "are", "use", "using", "write", "make",
}


def tokenize(text: str) -> set[str]:
    """Tập các từ (giữ dấu tiếng Việt), chữ thường."""
    return set(re.findall(r"[^\W_]+", str(text).lower()))


# ============================================================ tín hiệu
def gate_signals(results: list[tuple[Any, float]], query: str, analysis: QueryAnalysis) -> dict[str, Any]:
    """Tính các tín hiệu cho cổng từ kết quả tìm kiếm (danh sách (đoạn, khoảng cách))."""
    results = results[:GATE_TOP_K]
    specific_words = tokenize(query) - STOP_WORDS

    # Từ nằm trong tên riêng đã nhận diện ("hồ", "chí", "minh") KHÔNG tính là từ khóa trùng.
    # Nếu không, "Thành phố Hồ Chí Minh có quán cà phê nào đẹp?" tự đủ 3 từ trùng
    # chỉ vì tài liệu có nhắc tới Hồ Chí Minh.
    folded_query = fold(query)
    name_words: set[str] = set()
    for group in analysis.groups:
        for name in group.names:
            if fold(name) in folded_query:
                name_words |= tokenize(name)
    core_words = specific_words - name_words

    if not results:
        return {"best_distance": float("inf"), "matched": 0, "alias_hits": 0,
                "n_specific": len(specific_words), "matched_words": []}

    document_text = " ".join(doc.page_content for doc, _ in results if getattr(doc, "page_content", None))
    document_words = tokenize(document_text)
    return {
        "best_distance": min(float(distance) for _, distance in results),
        "matched": len(core_words & document_words),
        "alias_hits": alias_hits_in_text(analysis.groups, document_text),
        "n_specific": len(specific_words),
        "matched_words": sorted(specific_words & document_words),
    }


# ============================================================ quyết định
def decide(signals: dict[str, Any], query: str, mode: Optional[str] = None,
           raise_on_error: bool = False) -> tuple[bool, str]:
    """(có trả lời bằng tài liệu không, lý do). mode: "gray" (mặc định) | "always" | "off"."""
    mode = mode or settings.rag_topic_check

    if signals["n_specific"] == 0:
        return False, "no_specific_words"
    if signals["best_distance"] > MAX_DISTANCE:
        return False, "distance"

    enough_keywords = signals["matched"] >= MIN_MATCHED_WORDS
    if not enough_keywords and signals["alias_hits"] < 1:
        return False, "keywords"

    if mode == "off":
        return True, "pass_no_topic_check"
    # Câu chỉ qua nhờ alias KHÔNG được tin ngay: tên riêng cũng có trong câu hỏi đời thường.
    if mode != "always" and enough_keywords and signals["best_distance"] <= CONFIDENT_DISTANCE:
        return True, "confident"

    if is_history_question(query, raise_on_error=raise_on_error):
        return True, "topic_ok"
    return False, "topic_block"


# ============================================================ bộ phân loại chủ đề bằng LLM
_QUESTION_PROMPT = """Bạn là bộ lọc chủ đề cho trợ lý học tập môn LỊCH SỬ.

Quyết định câu hỏi dưới đây có thuộc phạm vi LỊCH SỬ hay không (lịch sử Việt Nam hoặc thế giới: sự kiện, nhân vật lịch sử, giai đoạn, chiến dịch, hiệp định, nhà nước, đường lối, cương lĩnh của Đảng...).

KHÔNG thuộc phạm vi: nấu ăn, ẩm thực, thể thao, toán, lập trình, thời tiết, giá cả, du lịch, giải trí, đời sống hằng ngày... Một câu chỉ nhắc đến địa danh hoặc tên riêng (Hà Nội, Hồ Chí Minh, Việt Nam...) nhưng hỏi về việc khác thì KHÔNG phải câu hỏi lịch sử.

CÂU HỎI: @@QUERY@@

Chỉ trả về JSON đúng dạng: {"is_history": true, "reason": "một câu ngắn"}"""

_DOCUMENT_PROMPT = """Bạn là bộ lọc tài liệu cho trợ lý học tập môn LỊCH SỬ.

Dưới đây là một số đoạn trích từ một tài liệu người dùng tải lên. Quyết định tài liệu có phải là tài liệu về LỊCH SỬ hay không (giáo trình, bài giảng, sách, tư liệu, đề cương, ghi chép về lịch sử Việt Nam hoặc thế giới; tiểu sử, văn kiện, tuyên ngôn, hiệp định lịch sử cũng tính).

KHÔNG phải: giáo trình toán/lý/hóa, lập trình, công thức nấu ăn, truyện tranh, hợp đồng, hóa đơn, CV, báo cáo kinh doanh, tài liệu về chủ đề khác.

CÁC ĐOẠN TRÍCH:
@@TEXT@@

Chỉ trả về JSON đúng dạng: {"is_history": true, "reason": "một câu ngắn"}"""

DOC_SAMPLE_PAGES = 6
DOC_SAMPLE_CHARS = 700
_CACHE_LIMIT = 512
_question_cache: dict[str, bool] = {}


def _ask_is_history(prompt: str) -> bool:
    data = llm.generate_json(prompt, fast=True)
    verdict = data.get("is_history") if isinstance(data, dict) else None
    if not isinstance(verdict, bool):
        raise ValueError(f"Phản hồi phân loại chủ đề không hợp lệ: {data!r}")
    return verdict


def is_history_question(query: str, raise_on_error: bool = False) -> bool:
    """LLM: câu hỏi có thuộc môn Lịch sử không?

    Khi lỗi (hết quota, JSON hỏng): raise_on_error=False -> False (chặn cho an toàn);
    raise_on_error=True -> ném lỗi để phía gọi báo "hệ thống đang lỗi" thay vì "ngoài chủ đề".
    """
    key = " ".join(str(query).lower().split())
    if key in _question_cache:
        return _question_cache[key]
    try:
        verdict = _ask_is_history(_QUESTION_PROMPT.replace("@@QUERY@@", str(query)))
    except Exception as exc:  # noqa: BLE001
        log.warning("Không phân loại được chủ đề câu hỏi: %s", exc)
        if raise_on_error:
            raise
        return False
    if len(_question_cache) >= _CACHE_LIMIT:
        _question_cache.clear()
    _question_cache[key] = verdict
    return verdict


def sample_document_text(documents: list, pages: int = DOC_SAMPLE_PAGES, chars: int = DOC_SAMPLE_CHARS) -> str:
    """Vài đoạn rải đều từ đầu tới cuối tài liệu (bỏ trang trống) để phân loại."""
    texts = [t for t in ((d.page_content or "").strip() for d in documents) if t]
    if len(texts) > pages:
        step = (len(texts) - 1) / (pages - 1)
        texts = [texts[round(i * step)] for i in range(pages)]
    return "\n---\n".join(" ".join(t.split())[:chars] for t in texts)


def is_history_document(documents: list, raise_on_error: bool = False) -> bool:
    """LLM: tài liệu tải lên có phải tài liệu lịch sử không? (xử lý lỗi như is_history_question)"""
    text = sample_document_text(documents)
    if not text:
        return False
    try:
        return _ask_is_history(_DOCUMENT_PROMPT.replace("@@TEXT@@", text))
    except Exception as exc:  # noqa: BLE001
        log.warning("Không phân loại được chủ đề tài liệu: %s", exc)
        if raise_on_error:
            raise
        return False
