"""Giáo viên soạn đề bằng AI và giao bài cho học sinh.

    POST /api/teacher/exams/generate   PDF -> đề nháp (chưa lưu), giáo viên xem lại và sửa
    POST /api/teacher/exams            giao bài (lưu + báo cho học sinh đang online)
    GET  /api/teacher/exams            các bài do mình tạo
"""
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from backend.config import settings
from backend.db import exams
from backend.deps import require_staff
from backend.services import exam_rules, rate_limit
from backend.services.exam_generation import generate_exam
from backend.services.realtime import hub

router = APIRouter(prefix="/api/teacher/exams")


@router.post("/generate")
def generate(
    file: UploadFile = File(...),
    count: int = Form(10),
    level: str = Form("Trung bình"),
    focus: str = Form(""),
    user: dict = Depends(require_staff),
):
    rate_limit.check("generate:" + str(user["user_id"]), 10, 600, "tạo đề")
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Chỉ hỗ trợ file PDF.")
    data = file.file.read(settings.max_pdf_bytes + 1)
    if len(data) > settings.max_pdf_bytes:
        raise HTTPException(400, "File quá lớn (tối đa 20MB).")
    return generate_exam(data, count, level, focus)


class PublishBody(BaseModel):
    title: str
    questions: list[dict[str, Any]]
    deadline: Optional[str] = None
    duration_minutes: Optional[int] = None
    mode: str = "practice"  # "test" = kiểm tra (có giờ, theo dõi rời tab) | "practice" = luyện tập


@router.post("")
def publish(body: PublishBody, user: dict = Depends(require_staff)):
    title = exam_rules.check_title(body.title)
    mode = exam_rules.check_mode(body.mode)
    questions = exam_rules.build_questions(body.questions)
    deadline = exam_rules.check_deadline(body.deadline)
    duration = exam_rules.check_duration(body.duration_minutes, mode)

    exams.create_exam(str(user["user_id"]), title, mode, deadline, duration, questions)
    hub.publish({"type": "exam_published", "title": title, "deadline": deadline, "duration": duration, "mode": mode},
                roles={"student"})
    return {"ok": True}


@router.get("")
def list_mine(user: dict = Depends(require_staff)):
    return [
        {
            "id": e["exam_id"],
            "title": e.get("title", ""),
            "question_count": len(e.get("questions") or []),
            "created_at": e.get("created_at"),
            "deadline": e.get("deadline"),
            "duration_minutes": e.get("duration_minutes"),
            "mode": exams.mode_of(e),
        }
        for e in exams.list_exams(owner_id=str(user["user_id"]))
    ]
