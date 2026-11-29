"""Quy tắc khi giáo viên/admin tạo hoặc sửa bài. Mọi nơi tạo/sửa bài đều đi qua đây,
nên các quy tắc chỉ được viết MỘT lần:

    - Hạn nộp phải ở tương lai (trừ khi giữ nguyên hạn cũ).
    - Thời gian làm bài từ 1 đến 300 phút.
    - Bài kiểm tra (mode "test") BẮT BUỘC có thời gian làm bài, vì đồng hồ của server
      dựa vào nó để từ chối bài nộp muộn.
    - Mỗi câu có nội dung, 2–6 đáp án không rỗng, đáp án đúng hợp lệ.
"""
from typing import Any, Optional

from backend.errors import AppError
from backend.services.grading import LETTERS
from backend.services.topics import normalize_topic
from backend.utils.time import now, parse_iso, to_utc_iso

MODES = ("test", "practice")
MIN_DURATION, MAX_DURATION = 1, 300
MIN_OPTIONS, MAX_OPTIONS = 2, len(LETTERS)


def check_title(title: str) -> str:
    title = (title or "").strip()
    if not title:
        raise AppError("Hãy đặt tên cho bài kiểm tra.")
    return title


def check_mode(mode: str) -> str:
    if mode not in MODES:
        raise AppError("Loại bài không hợp lệ.")
    return mode


def check_deadline(raw: Optional[str], previous: Optional[str] = None) -> Optional[str]:
    """Hạn nộp -> chuỗi ISO UTC (None = không đặt hạn)."""
    if not raw:
        return None
    deadline = parse_iso(raw)
    if deadline is None:
        raise AppError("Hạn nộp không hợp lệ.")
    old = parse_iso(previous)
    if old is not None and deadline == old:
        return previous  # giữ nguyên hạn cũ, kể cả khi hạn đó đã qua
    if deadline <= now():
        raise AppError("Hạn nộp phải ở thời điểm trong tương lai.")
    return to_utc_iso(deadline)


def check_duration(minutes: Optional[int], mode: str) -> Optional[int]:
    if minutes is not None and not MIN_DURATION <= minutes <= MAX_DURATION:
        raise AppError(f"Thời gian làm bài phải từ {MIN_DURATION} đến {MAX_DURATION} phút.")
    if mode == "test" and minutes is None:
        raise AppError("Bài kiểm tra bắt buộc có thời gian làm bài.")
    return minutes


def build_questions(items: list[dict[str, Any]], previous: Optional[list[Any]] = None) -> list[dict[str, Any]]:
    """Câu hỏi từ trình soạn đề -> dạng lưu trong MongoDB.

    items: [{"title", "options", "answer" (chỉ số), "explanation", "topic"?}]
    previous: câu hỏi cũ (khi sửa bài) để giữ chủ đề của câu không đổi nội dung.
    """
    if not items:
        raise AppError("Bài kiểm tra cần ít nhất 1 câu hỏi hợp lệ.")
    previous = previous or []
    stored = []
    for i, item in enumerate(items):
        number = i + 1
        title = str(item.get("title") or "").strip()
        options = [str(o).strip() for o in item.get("options") or []]
        answer = item.get("answer")
        if not title or not options or not all(options):
            raise AppError(f"Câu {number} chưa điền đủ nội dung.", 422)
        if not MIN_OPTIONS <= len(options) <= MAX_OPTIONS:
            raise AppError(f"Câu {number} phải có từ {MIN_OPTIONS} đến {MAX_OPTIONS} đáp án.", 422)
        if not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer < len(options):
            raise AppError(f"Câu {number}: đáp án đúng không hợp lệ.", 422)

        old = previous[i] if i < len(previous) and isinstance(previous[i], dict) else {}
        topic = item.get("topic") or (old.get("topic") if old.get("question") == title else None)
        stored.append({
            "question": title,
            "options": options,
            "correct_answer": LETTERS[answer],
            "explanation": str(item.get("explanation") or "").strip(),
            "topic": normalize_topic(topic, title, options[answer]),
        })
    return stored
