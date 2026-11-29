"""Quản lý bài đã giao: giáo viên chỉ quản lý bài của mình, admin quản lý mọi bài."""
from typing import Any, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.db import exams, results, users
from backend.db.audit import write_audit_log
from backend.deps import require_staff
from backend.errors import Forbidden, NotFound
from backend.services import exam_rules
from backend.services.grading import read_questions
from backend.services.realtime import hub
from backend.services.stats import exam_summary
from backend.utils.time import created_at

router = APIRouter(prefix="/api/manage/exams")


def load_owned(exam_id: str, user: dict[str, Any]) -> dict[str, Any]:
    exam = exams.get_exam(exam_id)
    if not exam:
        raise NotFound("Không tìm thấy bài kiểm tra.")
    if users.role_of(user) != "admin" and exams.owner_of(exam) != str(user["user_id"]):
        raise Forbidden("Bạn chỉ được quản lý bài kiểm tra do chính bạn tạo.")
    return exam


@router.get("")
def list_exams(user: dict = Depends(require_staff)):
    owner = None if users.role_of(user) == "admin" else str(user["user_id"])
    rows = exams.list_exams(owner_id=owner)
    ids = [str(e.get("exam_id")) for e in rows]
    summary = exam_summary(ids)
    leaves = results.leaves_by_exam(ids)
    names = users.names_by_id()
    out = []
    for e in rows:
        eid = str(e.get("exam_id"))
        s = summary.get(eid, {"submitted": 0, "avg_percent": None})
        out.append({
            "id": eid,
            "title": str(e.get("title") or "Bài kiểm tra"),
            "owner": names.get(exams.owner_of(e) or "", "—"),
            "created_at": created_at(e),
            "question_count": len(e.get("questions") or []),
            "deadline": e.get("deadline"),
            "duration": e.get("duration_minutes"),
            "mode": exams.mode_of(e),
            "leaves_total": leaves.get(eid, {}).get("total", 0),
            "leaves_students": leaves.get(eid, {}).get("students", 0),
            "submitted": s["submitted"],
            "avg_percent": s["avg_percent"],
        })
    return out


@router.get("/{exam_id}")
def get_exam(exam_id: str, user: dict = Depends(require_staff)):
    """Bài kèm ĐÁP ÁN (chỉ giáo viên/admin) để chỉnh sửa."""
    e = load_owned(exam_id, user)
    questions, skipped = read_questions(e)
    eid = str(e.get("exam_id"))
    return {
        "id": eid,
        "title": str(e.get("title") or "Bài kiểm tra"),
        "deadline": e.get("deadline"),
        "duration": e.get("duration_minutes"),
        "mode": exams.mode_of(e),
        "submitted": exam_summary([eid]).get(eid, {}).get("submitted", 0),
        "skipped": skipped,
        "questions": [
            {"title": q.title, "options": q.options, "answer": q.answer, "explanation": q.explanation, "topic": q.topic}
            for q in questions
        ],
    }


class QuestionIn(BaseModel):
    title: str = Field(max_length=1000)
    options: list[str] = Field(min_length=2, max_length=6)
    answer: int
    explanation: str = Field("", max_length=2000)
    topic: Optional[str] = Field(None, max_length=100)


class ExamIn(BaseModel):
    title: str = Field(max_length=200)
    deadline: Optional[str] = None
    duration_minutes: Optional[int] = None
    questions: list[QuestionIn] = Field(min_length=1, max_length=100)


@router.put("/{exam_id}")
def update_exam(exam_id: str, body: ExamIn, user: dict = Depends(require_staff)):
    e = load_owned(exam_id, user)
    mode = exams.mode_of(e)
    changes = {
        "title": exam_rules.check_title(body.title),
        "deadline": exam_rules.check_deadline(body.deadline, previous=e.get("deadline")),
        "duration_minutes": exam_rules.check_duration(body.duration_minutes, mode),
        "questions": exam_rules.build_questions([q.model_dump() for q in body.questions], previous=e.get("questions")),
    }
    exams.update_exam(e, changes)
    hub.publish({"type": "exam_updated", "exam_id": str(e.get("exam_id")), "title": changes["title"],
                 "deadline": changes["deadline"]}, roles={"student"})
    return {"ok": True}


@router.delete("/{exam_id}")
def delete_exam(exam_id: str, user: dict = Depends(require_staff)):
    e = load_owned(exam_id, user)
    exams.delete_exam(e)
    write_audit_log(user, "delete_exam", None, {"exam_id": str(e.get("exam_id")), "by_role": users.role_of(user)})
    hub.publish({"type": "exam_deleted", "exam_id": str(e.get("exam_id"))}, roles={"student"})
    return {"ok": True}
