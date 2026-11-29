"""Câu hỏi của bài được giao: đọc từ MongoDB, tạo đề cho học sinh, chấm điểm.

Nguyên tắc bảo mật: đáp án đúng và lời giải KHÔNG BAO GIỜ được gửi cho học sinh
trước khi nộp bài. Server chấm điểm, rồi mới trả `review` (đáp án + lời giải).
"""
import re
from dataclasses import dataclass
from typing import Any, Optional

from backend.db.exams import mode_of
from backend.services.topics import normalize_topic

LETTERS = "ABCDEF"
BLANK = -1  # câu bỏ trống (hết giờ tự nộp)


@dataclass
class Question:
    title: str
    options: list[str]
    answer: int          # chỉ số đáp án đúng (0 = A)
    explanation: str
    topic: str


def strip_option_letter(option: Any) -> str:
    """"B. Nhà Trần" -> "Nhà Trần" (dữ liệu cũ lưu kèm chữ cái đầu)."""
    return re.sub(r"^[A-Fa-f][\.\)]\s*", "", str(option)).strip()


def read_questions(exam: dict[str, Any]) -> tuple[list[Question], int]:
    """Câu hỏi hợp lệ của bài + số câu bị bỏ qua vì lỗi dữ liệu."""
    questions: list[Question] = []
    skipped = 0
    for raw in exam.get("questions") or []:
        if not isinstance(raw, dict):
            skipped += 1
            continue
        options = [strip_option_letter(o) for o in raw.get("options") or []]
        letter = str(raw.get("correct_answer", "")).strip()[:1].upper()
        answer = LETTERS.find(letter) if letter else -1
        if len(options) < 2 or not 0 <= answer < len(options):
            skipped += 1
            continue
        title = str(raw.get("question", ""))
        questions.append(Question(
            title=title,
            options=options,
            answer=answer,
            explanation=str(raw.get("explanation") or ""),
            topic=normalize_topic(raw.get("topic"), title, options[answer]),
        ))
    return questions, skipped


def questions_of(exam: dict[str, Any]) -> list[Question]:
    return read_questions(exam)[0]


def student_view(exam: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Đề gửi cho học sinh: KHÔNG có đáp án và lời giải. None nếu bài không có câu hợp lệ."""
    questions = questions_of(exam)
    if not questions:
        return None
    mode = mode_of(exam)
    return {
        "id": f"exam:{exam['exam_id']}",
        "title": str(exam.get("title") or "Bài kiểm tra"),
        "category": "Bài kiểm tra" if mode == "test" else "Luyện tập",
        "mode": mode,
        "level": "Giáo viên giao",
        "deadline": exam.get("deadline"),
        "duration": exam.get("duration_minutes"),
        "questions": [{"title": q.title, "options": q.options} for q in questions],
    }


def answers_are_valid(questions: list[Question], answers: list[int]) -> bool:
    return len(answers) == len(questions) and all(
        BLANK <= picked < len(q.options) for q, picked in zip(questions, answers)
    )


def grade(questions: list[Question], answers: list[int]) -> tuple[int, list[dict[str, Any]]]:
    """(số câu đúng, nhận xét từng câu). Câu bỏ trống tính là sai."""
    review = []
    for q, picked in zip(questions, answers):
        review.append({
            "picked": picked,
            "correct": picked == q.answer,
            "correct_answer": q.answer,
            "explanation": q.explanation,
        })
    return sum(item["correct"] for item in review), review
