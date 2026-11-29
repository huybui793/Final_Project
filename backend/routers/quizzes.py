"""Học sinh làm bài: danh sách bài, bắt đầu, nộp bài, xem kết quả và tiến độ.

Hai chế độ của bài giáo viên giao:
    practice  luyện tập: không giới hạn thời gian (trừ hạn nộp nếu có).
    test      kiểm tra : server ghi giờ bắt đầu ở /start và từ chối bài nộp quá giờ,
                         nên tải lại trang hay chỉnh đồng hồ máy tính đều không gian lận được.
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from backend.config import settings
from backend.db import exams, results
from backend.deps import current_user
from backend.services import learning
from backend.services.grading import answers_are_valid, grade, questions_of, student_view
from backend.services.realtime import hub
from backend.services.topics import guess_topic
from backend.utils.time import created_at, is_past, now, parse_iso

router = APIRouter(prefix="/api")


# ------------------------------------------------------------ đồng hồ làm bài
def seconds_left(exam: dict, started: Optional[str]) -> Optional[int]:
    """Số giây còn lại theo đồng hồ server = min(hết thời gian làm bài, hạn nộp). None = không giới hạn."""
    limits: list[float] = []
    duration = exam.get("duration_minutes")
    if duration:
        begun = parse_iso(started)
        elapsed = (now() - begun).total_seconds() if begun else 0
        limits.append(duration * 60 - elapsed)
    deadline = parse_iso(exam.get("deadline"))
    if deadline:
        limits.append((deadline - now()).total_seconds())
    return max(0, int(min(limits))) if limits else None


def _load_exam(exam_id: str) -> dict:
    exam = exams.get_exam(exam_id)
    if not exam or not questions_of(exam):
        raise HTTPException(404, "Không tìm thấy bài kiểm tra.")
    return exam


# ------------------------------------------------------------ danh sách
@router.get("/quizzes")
def list_quizzes(user: dict = Depends(current_user)):
    """Các bài chưa làm, dạng đề KHÔNG có đáp án."""
    done = results.done_exam_ids(str(user["user_id"]))
    out = []
    for exam in exams.list_exams():
        if str(exam.get("exam_id")) in done:
            continue
        view = student_view(exam)
        if view:
            out.append(view)
    return out


@router.get("/assignments")
def list_assignments(user: dict = Depends(current_user)):
    """Bài giáo viên giao + đã làm hay chưa (cho chuông thông báo)."""
    done = results.done_exam_ids(str(user["user_id"]))
    out = []
    for exam in exams.list_exams():
        questions = questions_of(exam)
        if not questions:
            continue
        exam_id = str(exam["exam_id"])
        out.append({
            "id": exam_id,
            "quiz_id": f"exam:{exam_id}",
            "title": str(exam.get("title") or "Bài kiểm tra"),
            "question_count": len(questions),
            "created_at": created_at(exam),
            "deadline": exam.get("deadline"),
            "duration": exam.get("duration_minutes"),
            "mode": exams.mode_of(exam),
            "done": exam_id in done,
        })
    return out


# ------------------------------------------------------------ làm bài
@router.post("/quizzes/{exam_id}/start")
def start_quiz(exam_id: str, user: dict = Depends(current_user)):
    exam = _load_exam(exam_id)
    user_id = str(user["user_id"])
    if exam_id in results.done_exam_ids(user_id):
        raise HTTPException(409, "Bạn đã nộp bài này rồi.")
    if is_past(exam.get("deadline")):
        raise HTTPException(403, "Bài đã hết hạn nộp.")
    started = exams.start_attempt(exam_id, user_id) if exams.mode_of(exam) == "test" else None
    left = seconds_left(exam, started)
    if left is not None and left <= 0:
        raise HTTPException(403, "Đã hết thời gian làm bài.")
    return {"remaining_seconds": left}


class SubmitBody(BaseModel):
    answers: list[int] = Field(max_length=200)  # chỉ số đáp án đã chọn, -1 = bỏ trống
    leaves: int = Field(default=0, ge=0, le=1000)  # số lần rời tab (trình duyệt báo, chỉ để tham khảo)


def _check_time(exam: dict, user_id: str) -> None:
    """Bài kiểm tra: phải đã bấm bắt đầu và nộp trong thời gian cho phép (+ một chút độ trễ mạng)."""
    started = exams.get_attempt(str(exam["exam_id"]), user_id)
    if started is None:
        raise HTTPException(403, "Bạn chưa bắt đầu bài kiểm tra này.")
    duration = exam.get("duration_minutes")
    begun = parse_iso(started)
    if duration and begun and (now() - begun).total_seconds() > duration * 60 + settings.submit_grace_seconds:
        raise HTTPException(403, "Đã hết thời gian làm bài, bài làm không được lưu.")


@router.post("/quizzes/{exam_id}/submit")
def submit_quiz(exam_id: str, body: SubmitBody, user: dict = Depends(current_user)):
    exam = _load_exam(exam_id)
    questions = questions_of(exam)
    user_id = str(user["user_id"])
    is_test = exams.mode_of(exam) == "test"

    if exam_id in results.done_exam_ids(user_id):
        raise HTTPException(409, "Bạn đã nộp bài kiểm tra này rồi.")
    if is_past(exam.get("deadline")):
        raise HTTPException(403, "Bài kiểm tra đã hết hạn nộp.")
    if is_test:
        _check_time(exam, user_id)
    if len(body.answers) != len(questions):
        raise HTTPException(422, "Bài làm chưa hoàn chỉnh.")
    if not answers_are_valid(questions, body.answers):
        raise HTTPException(422, "Đáp án không hợp lệ.")

    score, review = grade(questions, body.answers)

    # Ghi điểm TRƯỚC: unique index (user_id, exam_id) bảo đảm nếu hai request nộp cùng lúc
    # thì chỉ một request ghi được; request kia nhận 409 và không ghi thêm gì.
    try:
        row = results.save_score(user_id, str(exam.get("title") or "Bài kiểm tra"), score, len(questions),
                                 exam_id=exam_id)
    except DuplicateKeyError:
        raise HTTPException(409, "Bạn đã nộp bài kiểm tra này rồi.")

    results.save_answers(user_id, [
        {"topic": q.topic, "question": q.title, "is_correct": item["correct"]}
        for q, item in zip(questions, review)
    ])
    picked_text = {
        str(i): (q.options[picked] if picked >= 0 else "")
        for i, (q, picked) in enumerate(zip(questions, body.answers))
    }
    results.save_submission(exam_id, user_id, picked_text, score, len(questions), body.leaves if is_test else 0)
    hub.publish({"type": "submitted", "exam_id": exam_id}, user_ids={user_id})

    # Đáp án đúng và lời giải chỉ được trả về SAU khi đã nộp bài.
    return {**row, "review": review}


# ------------------------------------------------------------ kết quả
class AnswerItem(BaseModel):
    question: str = Field(max_length=1000)
    correct: bool
    answer_text: str = Field("", max_length=500)  # nội dung đáp án đúng, giúp đoán chủ đề


class ResultBody(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    score: int = Field(ge=0, le=200)
    total: int = Field(ge=1, le=200)
    items: list[AnswerItem] = Field(default_factory=list, max_length=200)  # tùy chọn: đúng/sai từng câu


@router.post("/results")
def add_practice_result(body: ResultBody, user: dict = Depends(current_user)):
    """Lưu kết quả bài luyện tập mẫu (chấm ở frontend). Có `items` thì dùng cho phân tích chủ đề yếu."""
    if body.score > body.total:
        raise HTTPException(422, "Điểm không hợp lệ.")
    user_id = str(user["user_id"])
    results.save_answers(user_id, [
        {"topic": guess_topic(i.question, i.answer_text), "question": i.question, "is_correct": i.correct}
        for i in body.items
    ])
    return results.save_score(user_id, body.title.strip(), body.score, body.total)


@router.get("/results")
def list_results(user: dict = Depends(current_user)):
    return results.recent_scores(str(user["user_id"]))


@router.get("/me/progress")
def my_progress(user: dict = Depends(current_user)):
    """Tỉ lệ đúng theo giai đoạn lịch sử, chủ đề yếu và câu hỏi gợi ý cho trợ lý AI."""
    return learning.progress(str(user["user_id"]))
