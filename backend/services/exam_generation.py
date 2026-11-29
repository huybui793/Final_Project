"""Dùng LLM soạn đề trắc nghiệm từ một file PDF giáo viên tải lên."""
import io
import logging
import re
from typing import Any

from backend.errors import AppError
from backend.rag import llm
from backend.services.topics import TOPICS, normalize_topic

log = logging.getLogger(__name__)

MAX_SOURCE_CHARS = 30000   # chỉ gửi phần đầu tài liệu cho LLM (giới hạn chi phí)
MIN_SOURCE_CHARS = 200
LEVELS = ("Cơ bản", "Trung bình", "Nâng cao")
MIN_COUNT, MAX_COUNT = 3, 20


def extract_pdf_text(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as exc:  # noqa: BLE001
        raise AppError("Không đọc được file PDF.") from exc
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def build_prompt(text: str, count: int, level: str, focus: str) -> str:
    focus_line = f"- Tập trung vào: {focus}\n" if focus else ""
    topics = "; ".join(TOPICS)
    return f"""Bạn là giáo viên Lịch sử Việt Nam. Dựa HOÀN TOÀN vào tài liệu bên dưới, hãy soạn {count} câu hỏi trắc nghiệm, mức độ "{level}".
Yêu cầu:
- Mỗi câu có đúng 4 đáp án, chỉ có 1 đáp án đúng.
- Chỉ hỏi những điều có trong tài liệu, không bịa thêm.
- Đáp án sai phải hợp lý, không quá lộ liễu.
- Mỗi câu có phần giải thích ngắn (1-2 câu) dựa trên tài liệu.
- Vị trí đáp án đúng phải phân bố đều, không dồn vào một vị trí.
- Mỗi câu ghi "topic" là MỘT giai đoạn lịch sử, chọn đúng tên trong danh sách: {topics}.
{focus_line}Chỉ trả về JSON hợp lệ, không thêm chữ nào khác, theo mẫu:
{{"title": "Tên bài kiểm tra", "questions": [{{"title": "Câu hỏi?", "options": ["A", "B", "C", "D"], "answer": 0, "explanation": "Giải thích", "topic": "Nhà Trần"}}]}}
("answer" là chỉ số từ 0 đến 3 của đáp án đúng.)

TÀI LIỆU:
{text}"""


def clean_generated(items: Any) -> list[dict[str, Any]]:
    """Giữ các câu LLM soạn đúng định dạng (4 đáp án, đáp án đúng 0–3), bỏ câu lỗi."""
    out = []
    for q in items if isinstance(items, list) else []:
        if not isinstance(q, dict):
            continue
        title = str(q.get("title", "")).strip()
        options = [str(o).strip() for o in q.get("options") or []]
        answer = q.get("answer")
        if not title or len(options) != 4 or not all(options):
            continue
        if not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer < 4:
            continue
        out.append({
            "title": title,
            "options": options,
            "answer": answer,
            "explanation": str(q.get("explanation", "")).strip(),
            "topic": normalize_topic(q.get("topic"), title, options[answer]),
        })
    return out


def generate_exam(pdf_bytes: bytes, count: int, level: str, focus: str) -> dict[str, Any]:
    """{"title": ..., "questions": [...]} để giáo viên xem lại và sửa trước khi giao."""
    text = extract_pdf_text(pdf_bytes)
    if len(text) < MIN_SOURCE_CHARS:
        raise AppError("Không đọc được chữ trong PDF. Có thể đây là file ảnh scan, "
                       "hãy dùng file có thể bôi đen chữ.")
    count = max(MIN_COUNT, min(count, MAX_COUNT))
    level = level if level in LEVELS else "Trung bình"

    prompt = build_prompt(text[:MAX_SOURCE_CHARS], count, level, focus.strip()[:200])
    try:
        data = llm.parse_json(llm.generate_text(prompt, temperature=0.4))
    except ValueError:
        data = {}
    except Exception as exc:  # noqa: BLE001
        log.warning("Lỗi gọi LLM khi soạn đề: %s", exc)
        raise AppError("AI chưa phản hồi được (có thể hết hạn mức). Vui lòng thử lại sau.", 502) from exc

    questions = clean_generated(data.get("questions") if isinstance(data, dict) else None)
    if not questions:
        raise AppError("AI chưa soạn được đề. Hãy thử lại.", 502)
    return {"title": str(data.get("title", "")).strip(), "questions": questions}
