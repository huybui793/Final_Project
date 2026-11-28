
import os
import re

from dotenv import load_dotenv

from core import llm_provider
from core.doc_scope import scoped_retriever, visible_filter
from core.history_nlu import alias_hits_in_text, alias_note, analyze_query, fold
from core.ytb_process import search_youtube_videos

load_dotenv()

# ============================================================
# CẤU HÌNH
# ============================================================

# Model và nhà cung cấp LLM cấu hình bằng LLM_PROVIDER / LLM_MODEL (xem core/llm_provider.py).

# Dùng ngưỡng ban đầu dựa trên log Chroma hiện tại.
# Với distance score, giá trị càng nhỏ thường càng gần.
MAX_DISTANCE = 0.75

# Số từ đặc trưng của câu hỏi phải trùng với đoạn tài liệu tìm được.
MIN_MATCHED_WORDS = 2

# Vùng "chắc chắn": khoảng cách đủ nhỏ VÀ đủ từ khóa trùng thì tin ngay, không cần hỏi LLM.
CONFIDENT_DISTANCE = 0.62

# Bước kiểm tra chủ đề bằng LLM, chặn câu ngoài lịch sử vẫn lọt cổng
# khoảng cách + từ khóa (vd. "Cách nấu phở bò Hà Nội", "Thành phố Hồ Chí Minh có quán cà phê nào đẹp?"):
#   "gray"   : hỏi LLM với mọi câu chưa ở vùng chắc chắn, và LUÔN hỏi khi câu chỉ qua cổng nhờ alias (mặc định)
#   "always" : luôn hỏi LLM với mọi câu đã qua cổng (chặt nhất, thêm ~1 lượt gọi)
#   "off"    : tắt, giữ hành vi cũ
TOPIC_CHECK_MODE = os.getenv("RAG_TOPIC_CHECK", "gray").strip().lower()

# Các từ phổ biến không đủ để xác định chủ đề của câu hỏi.
STOP_WORDS = {
    "và", "là", "của", "có", "cho", "trong", "một",
    "những", "các", "được", "với", "từ", "đến", "khi",
    "thì", "mà", "này", "đó", "theo", "vì", "do",
    "về", "tại", "sau", "trước", "nào", "như", "sao",
    "thế", "nào", "cách", "viết", "làm", "sử", "dụng",
    "ứng", "bằng", "tài", "liệu", "năm", "không", "phải",
    "hay", "hoặc", "để", "ra", "đang", "đã", "sẽ",
    "bao", "nhiêu", "ai", "gì", "the", "and", "how",
    "what", "is", "are", "use", "using", "write", "make",
}


# ============================================================
# TIỆN ÍCH XỬ LÝ TỪ KHÓA
# ============================================================

def tokenize(text):
    """Tách từ, giữ nguyên dấu tiếng Việt."""
    return set(re.findall(r"[^\W_]+", str(text).lower()))


_TOPIC_PROMPT = """Bạn là bộ lọc chủ đề cho trợ lý học tập môn LỊCH SỬ.

Quyết định câu hỏi dưới đây có thuộc phạm vi LỊCH SỬ hay không (lịch sử Việt Nam hoặc thế giới: sự kiện, nhân vật lịch sử, giai đoạn, chiến dịch, hiệp định, nhà nước, đường lối, cương lĩnh của Đảng...).

KHÔNG thuộc phạm vi: nấu ăn, ẩm thực, thể thao, toán, lập trình, thời tiết, giá cả, du lịch, giải trí, đời sống hằng ngày... Một câu chỉ nhắc đến địa danh hoặc tên riêng (Hà Nội, Hồ Chí Minh, Việt Nam...) nhưng hỏi về việc khác thì KHÔNG phải câu hỏi lịch sử.

CÂU HỎI: @@QUERY@@

Chỉ trả về JSON đúng dạng: {"is_history": true, "reason": "một câu ngắn"}"""

_topic_cache = {}


def is_history_question(query, raise_on_error=False):
    """Hỏi LLM xem câu hỏi có thuộc phạm vi lịch sử không.

    Lỗi (hết quota, mất mạng, JSON hỏng) được coi là KHÔNG chắc chắn nên mặc
    định trả False (chặn). Với raise_on_error=True thì ném lỗi để phía gọi
    phân biệt "ngoài chủ đề" với "hệ thống đang lỗi" (-> rag_error).
    """
    key = " ".join(str(query).lower().split())
    if key in _topic_cache:
        return _topic_cache[key]

    try:
        data = llm_provider.generate_json(
            _TOPIC_PROMPT.replace("@@QUERY@@", str(query)), fast=True
        )
        verdict = data.get("is_history") if isinstance(data, dict) else None
        if not isinstance(verdict, bool):
            raise ValueError(f"Phản hồi phân loại chủ đề không hợp lệ: {data!r}")
    except Exception as exc:
        print(f"[RELEVANCE] Lỗi kiểm tra chủ đề: {exc}")
        if raise_on_error:
            raise
        return False

    if len(_topic_cache) > 512:
        _topic_cache.clear()
    _topic_cache[key] = verdict
    return verdict


_DOC_PROMPT = """Bạn là bộ lọc tài liệu cho trợ lý học tập môn LỊCH SỬ.

Dưới đây là một số đoạn trích từ một tài liệu người dùng tải lên. Quyết định tài liệu có phải là tài liệu về LỊCH SỬ hay không (giáo trình, bài giảng, sách, tư liệu, đề cương, ghi chép về lịch sử Việt Nam hoặc thế giới; tiểu sử, văn kiện, tuyên ngôn, hiệp định lịch sử cũng tính).

KHÔNG phải: giáo trình toán/lý/hóa, lập trình, công thức nấu ăn, truyện tranh, hợp đồng, hóa đơn, CV, báo cáo kinh doanh, tài liệu về chủ đề khác.

CÁC ĐOẠN TRÍCH:
@@TEXT@@

Chỉ trả về JSON đúng dạng: {"is_history": true, "reason": "một câu ngắn"}"""

DOC_SAMPLE_PAGES = 6
DOC_SAMPLE_CHARS = 700


def sample_document_text(documents, pages=DOC_SAMPLE_PAGES, chars=DOC_SAMPLE_CHARS):
    """Lấy vài đoạn rải đều từ đầu tới cuối tài liệu (bỏ trang trống) để phân loại chủ đề."""
    texts = [(d.page_content or "").strip() for d in documents]
    texts = [t for t in texts if t]
    if not texts:
        return ""
    if len(texts) > pages:
        step = (len(texts) - 1) / (pages - 1)
        texts = [texts[round(i * step)] for i in range(pages)]
    return "\n---\n".join(" ".join(t.split())[:chars] for t in texts)


def is_history_document(documents, raise_on_error=False):
    """Hỏi LLM xem tài liệu tải lên có thuộc chủ đề lịch sử không.

    Lỗi LLM -> False (chặn) nếu raise_on_error=False; ngược lại ném lỗi để phía gọi
    phân biệt "sai chủ đề" với "hệ thống đang lỗi"."""
    text = sample_document_text(documents)
    if not text:
        return False
    try:
        data = llm_provider.generate_json(_DOC_PROMPT.replace("@@TEXT@@", text), fast=True)
        verdict = data.get("is_history") if isinstance(data, dict) else None
        if not isinstance(verdict, bool):
            raise ValueError(f"Phản hồi phân loại tài liệu không hợp lệ: {data!r}")
    except Exception as exc:
        print(f"[UPLOAD] Lỗi kiểm tra chủ đề tài liệu: {exc}")
        if raise_on_error:
            raise
        return False
    return verdict


def gate_signals(vector_store, query, analysis=None, owner_id=None):
    """Các tín hiệu dùng để quyết định cổng liên quan (ném lỗi nếu tìm kiếm lỗi).

    owner_id: chỉ xét tài liệu chung + tài liệu riêng của người này (None = không lọc)."""
    analysis = analysis or analyze_query(query)

    # Tìm bằng câu hỏi đã mở rộng alias; từ khóa vẫn tính trên câu gốc.
    flt = visible_filter(owner_id)
    search_kwargs = {"filter": flt} if flt else {}
    results = vector_store.similarity_search_with_score(analysis.expanded, k=2, **search_kwargs)

    specific_words = tokenize(query) - STOP_WORDS

    # Từ nằm trong tên riêng đã nhận diện (vd. "hồ", "chí", "minh") không tính là
    # "từ khóa trùng": nếu không, "Thành phố Hồ Chí Minh có quán cà phê nào đẹp?"
    # tự đủ 3 từ trùng chỉ vì tài liệu nhắc đến Hồ Chí Minh.
    folded_query = fold(query)
    alias_tokens = set()
    for group in analysis.groups:
        for name in group.names:
            if fold(name) in folded_query:
                alias_tokens |= tokenize(name)
    core_words = specific_words - alias_tokens

    if not results:
        return {
            "best_distance": float("inf"),
            "matched": 0,
            "alias_hits": 0,
            "n_specific": len(specific_words),
            "matched_words": [],
            "analysis": analysis,
        }

    document_text = " ".join(
        doc.page_content
        for doc, _score in results
        if getattr(doc, "page_content", None)
    )
    document_words = tokenize(document_text)
    matched_words = specific_words & document_words

    return {
        # similarity_search_with_score trả distance: càng thấp càng gần.
        "best_distance": min(float(score) for _doc, score in results),
        "matched": len(core_words & document_words),
        "alias_hits": alias_hits_in_text(analysis.groups, document_text),
        "n_specific": len(specific_words),
        "matched_words": sorted(matched_words),
        "analysis": analysis,
    }


def decide_relevance(signals, query, raise_on_error=False):
    """Quyết định có đưa câu hỏi vào RAG không. Trả về (is_relevant, lý do).

    Thứ tự: từ khóa đặc trưng -> khoảng cách -> (từ khóa trùng hoặc alias) -> kiểm tra chủ đề.

    Alias khớp (vd. "Hồ Chí Minh", "30 tháng 4") đủ để qua bước từ khóa nhưng
    KHÔNG đủ để tin là câu hỏi lịch sử: tên riêng cũng xuất hiện trong câu hỏi
    đời thường. Vì vậy câu chỉ qua cổng nhờ alias luôn phải qua kiểm tra chủ đề.
    """
    if signals["n_specific"] == 0:
        return False, "no_specific_words"
    if signals["best_distance"] > MAX_DISTANCE:
        return False, "distance"

    keywords_ok = signals["matched"] >= MIN_MATCHED_WORDS
    if not keywords_ok and signals["alias_hits"] < 1:
        return False, "keywords"

    mode = TOPIC_CHECK_MODE
    if mode == "off":
        return True, "pass_no_topic_check"
    if mode != "always" and keywords_ok and signals["best_distance"] <= CONFIDENT_DISTANCE:
        return True, "confident"

    if is_history_question(query, raise_on_error=raise_on_error):
        return True, "topic_ok"
    return False, "topic_block"


def check_relevance(vector_store, query, raise_on_error=False, analysis=None, owner_id=None):
    """
    Kiểm tra câu hỏi có liên quan đến tài liệu lịch sử trong vector store không.

    Kết hợp:
    1. Distance score của kết quả tìm kiếm.
    2. Mức độ trùng khớp từ khóa đặc trưng.
    3. Tên gọi khác (alias) của nhân vật/triều đại/sự kiện: tài liệu ghi
       "Quang Trung" vẫn khớp câu hỏi "Nguyễn Huệ".
    4. Kiểm tra chủ đề bằng LLM cho các câu chưa chắc chắn (xem decide_relevance).

    Trả về True nếu câu hỏi có đủ dấu hiệu liên quan.
    """
    analysis = analysis or analyze_query(query)

    try:
        signals = gate_signals(vector_store, query, analysis, owner_id=owner_id)
    except Exception as exc:
        print(f"[RELEVANCE] Lỗi tìm kiếm vector: {exc}")
        # Lỗi hạ tầng (hết quota, mất mạng) khác với "câu hỏi ngoài tài liệu".
        if raise_on_error:
            raise
        return False

    is_relevant, reason = decide_relevance(
        signals, query, raise_on_error=raise_on_error
    )

    print("\n========== DEBUG RELEVANCE ==========")
    print("Query:", query)
    print("Matched words:", signals["matched_words"])
    print("Alias hits:", signals["alias_hits"], [g.canonical for g in analysis.groups])
    print("Time hint:", analysis.time_hint.as_dict())
    print("Best distance:", round(signals["best_distance"], 4))
    print("Relevant:", is_relevant, f"({reason})")
    print("=====================================\n")

    return is_relevant


# ============================================================
# YOUTUBE FALLBACK
# ============================================================

def youtube_fallback(query):
    """Tìm video YouTube khi câu hỏi không thuộc tài liệu."""
    try:
        videos = search_youtube_videos(query)

        if videos is None:
            videos = []

        return {
            "type": "youtube_fallback",
            "message": (
                "Câu hỏi chưa được xác định là có trong tài liệu. "
                "Dưới đây là các video YouTube có thể giúp bạn tìm hiểu thêm."
                if videos
                else
                "Không tìm thấy video phù hợp. "
                "Bạn có thể thử diễn đạt câu hỏi theo cách khác."
            ),
            "videos": videos,
        }

    except Exception as exc:
        print(f"[YOUTUBE] Lỗi tìm kiếm video: {exc}")

        return {
            "type": "youtube_fallback",
            "message": (
                "Câu hỏi nằm ngoài phạm vi tài liệu, nhưng hiện tại "
                "không thể tìm video YouTube. Vui lòng thử lại sau."
            ),
            "videos": [],
        }


# ============================================================
# SINH CÂU TRẢ LỜI TỪ TÀI LIỆU
# ============================================================

def _page_ranges(pages):
    """[1, 2, 3, 7] -> "1–3, 7"."""
    pages = sorted(set(pages))
    parts, start, prev = [], None, None
    for p in pages + [None]:
        if start is None:
            start = prev = p
        elif p is not None and p == prev + 1:
            prev = p
        else:
            parts.append(str(start) if start == prev else f"{start}–{prev}")
            start = prev = p
    return ", ".join(parts)


def _format_sources(metadatas):
    """
    Gộp nguồn trích dẫn theo file:
    "a.pdf (trang 1, 3, 7); b.pdf (trang 2–4)".
    """
    files = {}  # tên file -> tập số trang; giữ thứ tự xuất hiện đầu tiên

    for metadata in metadatas:
        source = metadata.get("source") or metadata.get("file_path")
        if not source:
            continue

        name = os.path.basename(str(source).replace("\\", "/"))
        pages = files.setdefault(name, set())

        # PyPDFLoader đánh số trang từ 0.
        page = metadata.get("page")
        if isinstance(page, int):
            pages.add(page + 1)

    return [
        f"{name} (trang {_page_ranges(pages)})" if pages else name
        for name, pages in files.items()
    ]


def _dedupe_documents(documents):
    """Bỏ các đoạn cha trùng nội dung (vd. do một file bị index nhiều lần)."""
    seen = set()
    unique = []
    for doc in documents:
        key = " ".join(str(getattr(doc, "page_content", "")).split())
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(doc)
    return unique


def generate_rag_answer(retriever, query, search_query=None, note="", owner_id=None):
    """Truy xuất tài liệu cha và dùng LLM tạo câu trả lời (owner_id: lọc theo phạm vi tài liệu)."""
    documents = scoped_retriever(retriever, owner_id).invoke(search_query or query)

    if not documents:
        return {
            "type": "rag_answer",
            "answer": (
                "Chưa tìm thấy đoạn tài liệu đủ phù hợp để trả lời "
                "câu hỏi này. Bạn hãy thử diễn đạt cụ thể hơn."
            ),
            "source": "",
        }

    # Giới hạn số tài liệu đưa vào prompt.
    selected_documents = _dedupe_documents(documents)[:3]

    context_parts = []
    metadatas = []

    for index, doc in enumerate(selected_documents, start=1):
        content = getattr(doc, "page_content", "")

        if content:
            context_parts.append(
                f"[Tài liệu {index}]\n{content}"
            )

        metadatas.append(getattr(doc, "metadata", {}) or {})

    sources = _format_sources(metadatas)

    context = "\n\n".join(context_parts)

    if not context.strip():
        return {
            "type": "rag_answer",
            "answer": "Không đọc được nội dung từ tài liệu truy xuất.",
            "source": "",
        }

    note = f"- {note}\n" if note else ""

    prompt = f"""
Bạn là trợ lý học tập môn Lịch sử.

Hãy trả lời câu hỏi dựa trên tài liệu được cung cấp.

Quy tắc:
- Ưu tiên thông tin có trong tài liệu.
- Không tự bịa ra ngày tháng, sự kiện hoặc dữ kiện.
- Nếu tài liệu không đủ thông tin để trả lời, hãy nói rõ điều đó.
- Trình bày bằng tiếng Việt, rõ ràng, dễ hiểu.
- Có thể dùng các gạch đầu dòng khi phù hợp.
{note}
NỘI DUNG TÀI LIỆU:
{context}

CÂU HỎI:
{query}

CÂU TRẢ LỜI:
"""

    try:
        answer = llm_provider.generate_text(prompt, temperature=0.2)

        return {
            "type": "rag_answer",
            "answer": str(answer),
            "source": "; ".join(sources),
        }

    except Exception as exc:
        print(f"[RAG] Lỗi khi gọi LLM: {exc}")

        return {
            "type": "rag_answer",
            "answer": (
                "Đã tìm thấy tài liệu liên quan nhưng chưa thể tạo "
                "câu trả lời. Vui lòng thử lại sau."
            ),
            "source": "; ".join(sources),
            "error": str(exc),
        }


# ============================================================
# HÀM CHÍNH ĐƯỢC GỌI TỪ STREAMLIT VÀ TEST
# ============================================================

OFF_TOPIC_MESSAGE = (
    "Câu hỏi này nằm ngoài phạm vi lịch sử của trợ lý Sử Việt. "
    "Bạn hãy hỏi về sự kiện, nhân vật, triều đại hoặc giai đoạn lịch sử nhé."
)


def out_of_documents_response(query):
    """Câu hỏi không có trong tài liệu: chỉ gợi ý YouTube nếu đây vẫn là câu hỏi lịch sử.

    Câu hỏi ngoài chủ đề (quán cà phê, thời tiết...) thì từ chối lịch sự, không gợi ý video.
    Lỗi LLM -> rag_error (không đoán)."""
    try:
        on_topic = is_history_question(query, raise_on_error=True)
    except Exception as exc:
        return {
            "type": "rag_error",
            "message": (
                "Chưa kiểm tra được chủ đề câu hỏi lúc này (có thể do hết hạn mức "
                "API hoặc lỗi kết nối). Vui lòng thử lại sau ít phút."
            ),
            "error": str(exc),
        }
    if on_topic:
        return youtube_fallback(query)
    return {"type": "rag_answer", "answer": OFF_TOPIC_MESSAGE, "source": ""}


def answer_question(retriever, vector_store, query, owner_id=None):
    """
    Luồng xử lý:
    - Câu hỏi liên quan tài liệu -> RAG + Gemini.
    - Câu hỏi ngoài tài liệu -> YouTube fallback.
    """
    query = str(query).strip()

    if not query:
        return {
            "type": "rag_answer",
            "answer": "Bạn hãy nhập câu hỏi trước nhé.",
            "source": "",
        }

    analysis = analyze_query(query)

    print("\n========== DEBUG RAG ==========")
    print("DEBUG query:", query)
    if analysis.expanded != query:
        print("DEBUG expanded:", analysis.expanded)

    try:
        is_relevant = check_relevance(
            vector_store, query, raise_on_error=True, analysis=analysis, owner_id=owner_id
        )
    except Exception as exc:
        # Không đẩy sang YouTube: người dùng cần biết hệ thống đang lỗi.
        return {
            "type": "rag_error",
            "message": (
                "Chưa truy xuất được tài liệu lúc này (có thể do hết hạn mức "
                "API hoặc lỗi kết nối). Vui lòng thử lại sau ít phút."
            ),
            "error": str(exc),
        }

    print("DEBUG is_relevant:", is_relevant)
    print("================================\n")

    if is_relevant:
        result = generate_rag_answer(
            retriever,
            query,
            search_query=analysis.expanded,
            note=alias_note(analysis.groups),
            owner_id=owner_id,
        )
    else:
        result = out_of_documents_response(query)

    # Giao diện có thể dùng để gợi ý "Xem trên dòng thời gian" (năm / khoảng năm).
    if isinstance(result, dict) and analysis.time_hint:
        result["time_hint"] = analysis.time_hint.as_dict()

    return result
