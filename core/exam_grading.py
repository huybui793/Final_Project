"""Chuẩn hoá và chấm bài kiểm tra do giáo viên giao.

Tách khỏi api_server.py để chấm điểm ở phía server và để test mà không cần
Mongo/FastAPI. Đáp án đúng KHÔNG bao giờ được đưa vào payload gửi cho học sinh
trước khi nộp bài; chỉ trả lại trong phần `review` sau khi đã nộp.
"""
import re
from typing import Any, Optional


def option_text(option: Any) -> str:
    return re.sub(r"^[A-Da-d][\.\)]\s*", "", str(option)).strip()


def parse_exam(exam: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Trả về [(câu gốc trong MongoDB, câu đã chuẩn hoá)], bỏ câu lỗi.

    Câu đã chuẩn hoá còn chứa `answer`: chỉ dùng ở server, không gửi cho client.
    """
    pairs = []
    for raw in exam.get("questions") or []:
        options = [option_text(o) for o in raw.get("options") or []]
        letter = str(raw.get("correct_answer", "")).strip()[:1].upper()
        answer = ord(letter) - 65 if letter else -1
        if len(options) < 2 or not 0 <= answer < len(options):
            continue
        pairs.append((raw, {
            "title": str(raw.get("question", "")),
            "options": options,
            "answer": answer,
            "explanation": str(raw.get("explanation") or ""),
        }))
    return pairs


def exam_to_quiz(exam: dict[str, Any]) -> Optional[dict[str, Any]]:
    """Payload gửi cho học sinh: không có đáp án đúng và không có lời giải."""
    pairs = parse_exam(exam)
    if not pairs:
        return None
    mode = "test" if exam.get("mode") == "test" else "practice"
    return {
        "id": f"exam:{exam['exam_id']}",
        "title": str(exam.get("title") or "Bài kiểm tra"),
        "category": "Bài kiểm tra" if mode == "test" else "Luyện tập",
        "mode": mode,
        "level": "Giáo viên giao",
        "deadline": exam.get("deadline"),
        "duration": exam.get("duration_minutes"),
        "questions": [
            {"title": parsed["title"], "options": parsed["options"]}
            for _, parsed in pairs
        ],
    }


def answers_are_valid(pairs, answers) -> bool:
    """-1 nghĩa là câu bỏ trống (hết giờ tự nộp)."""
    return len(answers) == len(pairs) and all(
        -1 <= a < len(parsed["options"]) for (_, parsed), a in zip(pairs, answers)
    )


def grade(pairs, answers) -> tuple[int, list[dict[str, Any]]]:
    """Chấm bài ở server. Trả về (điểm, review từng câu)."""
    score = 0
    review = []
    for (_, parsed), picked in zip(pairs, answers):
        correct = picked == parsed["answer"]
        score += int(correct)
        review.append({
            "picked": picked,
            "correct": correct,
            "correct_answer": parsed["answer"],
            "explanation": parsed["explanation"],
        })
    return score, review
