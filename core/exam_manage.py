"""CRUD bài kiểm tra: giáo viên quản lý bài của mình, admin quản lý mọi bài."""
import re
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from core.admin_api import users_col
from core.realtime import hub
from database.database import db, exam_submissions_col, exams_col, write_admin_log

results_col = db["learning_results"]
OWNER_KEYS = ("created_by", "teacher_id", "creator_id")
LETTERS = "ABCDEF"


class QuestionIn(BaseModel):
    title: str = Field(max_length=1000)
    options: list[str] = Field(min_length=2, max_length=6)
    answer: int
    explanation: str = Field("", max_length=2000)


class ExamIn(BaseModel):
    title: str = Field(max_length=200)
    deadline: Optional[str] = None
    duration_minutes: Optional[int] = None
    questions: list[QuestionIn] = Field(min_length=1, max_length=100)


def _key(eid: str) -> dict[str, Any]:
    ids: list[Any] = [eid]
    if eid.isdigit():
        ids.append(int(eid))
    return {"exam_id": {"$in": ids}}


def _owner(e: dict[str, Any]) -> Optional[str]:
    for k in OWNER_KEYS:
        if e.get(k):
            return str(e[k])
    return None


def _created(e: dict[str, Any]) -> Optional[str]:
    raw = e.get("created_at")
    if raw:
        return str(raw)
    try:
        return e["_id"].generation_time.isoformat()
    except Exception:
        return None


def _dt(raw: Any) -> Optional[datetime]:
    if not raw:
        return None
    try:
        d = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _option_text(o: Any) -> str:
    return re.sub(r"^[A-Da-d][\.\)]\s*", "", str(o)).strip()


def _stats(exam_ids: list[str]) -> dict[str, dict[str, float]]:
    """Số học sinh đã nộp và điểm trung bình (lần nộp mới nhất của mỗi người)."""
    latest: dict[tuple[str, str], dict[str, Any]] = {}
    cursor = results_col.find(
        {"exam_id": {"$in": exam_ids}},
        {"_id": 0, "user_id": 1, "exam_id": 1, "score": 1, "total": 1, "date": 1},
    )
    for r in cursor:
        if (r.get("total") or 0) <= 0:
            continue
        k = (str(r["user_id"]), str(r["exam_id"]))
        old = latest.get(k)
        if old is None or str(r.get("date") or "") > str(old.get("date") or ""):
            latest[k] = r
    out: dict[str, dict[str, float]] = {}
    for (_, x), r in latest.items():
        s = out.setdefault(x, {"n": 0, "sum": 0.0})
        s["n"] += 1
        s["sum"] += (r.get("score") or 0) / r["total"] * 100
    return out


def _leaves(exam_ids: list[str]) -> dict[str, dict[str, int]]:
    """Tổng số lần rời tab và số học sinh có rời tab, theo từng bài (chỉ bài kiểm tra có ghi)."""
    out: dict[str, dict[str, int]] = {}
    for r in exam_submissions_col.find({"exam_id": {"$in": exam_ids}}, {"_id": 0, "exam_id": 1, "leaves": 1}):
        n = int(r.get("leaves") or 0)
        s = out.setdefault(str(r.get("exam_id")), {"total": 0, "students": 0})
        s["total"] += n
        s["students"] += 1 if n > 0 else 0
    return out


def build_router(current_user) -> APIRouter:
    router = APIRouter(prefix="/api/manage/exams")

    def staff(user: dict = Depends(current_user)):
        if user.get("role") not in ("teacher", "admin"):
            raise HTTPException(status_code=403, detail="Không có quyền truy cập.")
        return user

    def load_owned(eid: str, user: dict) -> dict[str, Any]:
        exam = exams_col.find_one(_key(eid))
        if not exam:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài kiểm tra.")
        if user.get("role") != "admin" and _owner(exam) != str(user["user_id"]):
            raise HTTPException(
                status_code=403,
                detail="Bạn chỉ được quản lý bài kiểm tra do chính bạn tạo.",
            )
        return exam

    @router.get("")
    def list_exams(user: dict = Depends(staff)):
        if user.get("role") == "admin":
            query: dict[str, Any] = {}
        else:
            uid = str(user["user_id"])
            query = {"$or": [{k: uid} for k in OWNER_KEYS]}
        exams = list(exams_col.find(query).sort("_id", -1))
        ids = [str(e.get("exam_id")) for e in exams]
        stats = _stats(ids)
        leaves = _leaves(ids)
        names = {
            str(u.get("user_id")): str(u.get("name") or "")
            for u in users_col.find({}, {"user_id": 1, "name": 1})
        }
        out = []
        for e in exams:
            eid = str(e.get("exam_id"))
            s = stats.get(eid)
            out.append({
                "id": eid,
                "title": str(e.get("title") or "Bài kiểm tra"),
                "owner": names.get(_owner(e) or "", "—"),
                "created_at": _created(e),
                "question_count": len(e.get("questions") or []),
                "deadline": e.get("deadline"),
                "duration": e.get("duration_minutes"),
                "mode": e.get("mode") or "practice",
                "leaves_total": leaves.get(eid, {}).get("total", 0),
                "leaves_students": leaves.get(eid, {}).get("students", 0),
                "submitted": int(s["n"]) if s else 0,
                "avg_percent": round(s["sum"] / s["n"]) if s else None,
            })
        return out

    @router.get("/{eid}")
    def get_exam(eid: str, user: dict = Depends(staff)):
        e = load_owned(eid, user)
        questions, skipped = [], 0
        for raw in e.get("questions") or []:
            if not isinstance(raw, dict):
                skipped += 1
                continue
            opts = [_option_text(o) for o in raw.get("options") or []]
            letter = str(raw.get("correct_answer", "")).strip()[:1].upper()
            ans = LETTERS.find(letter) if letter else -1
            if len(opts) < 2 or not 0 <= ans < len(opts):
                skipped += 1
                continue
            questions.append({
                "title": str(raw.get("question", "")),
                "options": opts,
                "answer": ans,
                "explanation": str(raw.get("explanation") or ""),
            })
        key = str(e.get("exam_id"))
        s = _stats([key]).get(key)
        return {
            "id": key,
            "title": str(e.get("title") or "Bài kiểm tra"),
            "deadline": e.get("deadline"),
            "duration": e.get("duration_minutes"),
            "mode": e.get("mode") or "practice",
            "submitted": int(s["n"]) if s else 0,
            "skipped": skipped,
            "questions": questions,
        }

    @router.put("/{eid}")
    def update_exam(eid: str, body: ExamIn, user: dict = Depends(staff)):
        e = load_owned(eid, user)
        title = body.title.strip()
        if not title:
            raise HTTPException(status_code=422, detail="Tên bài kiểm tra không được để trống.")
        mins = body.duration_minutes
        if mins is not None and not 1 <= mins <= 300:
            raise HTTPException(status_code=400, detail="Thời gian làm bài phải từ 1 đến 300 phút.")
        if e.get("mode") == "test" and mins is None:
            # Bài kiểm tra bắt buộc có giờ; nếu xóa giờ thì đồng hồ server không còn giới hạn nào.
            raise HTTPException(status_code=400, detail="Bài kiểm tra bắt buộc có thời gian làm bài.")

        deadline = None
        if body.deadline:
            d = _dt(body.deadline)
            if d is None:
                raise HTTPException(status_code=400, detail="Hạn nộp không hợp lệ.")
            old = _dt(e.get("deadline"))
            unchanged = old is not None and d == old
            if not unchanged and d <= datetime.now(timezone.utc):
                raise HTTPException(status_code=400, detail="Hạn nộp phải ở thời điểm trong tương lai.")
            deadline = e.get("deadline") if unchanged else d.astimezone(timezone.utc).isoformat()

        old_q = e.get("questions") or []
        questions = []
        for i, q in enumerate(body.questions):
            opts = [o.strip() for o in q.options]
            if not q.title.strip() or not all(opts):
                raise HTTPException(status_code=422, detail=f"Câu {i + 1} chưa điền đủ nội dung.")
            if not 0 <= q.answer < len(opts):
                raise HTTPException(status_code=422, detail=f"Câu {i + 1}: đáp án đúng không hợp lệ.")
            prev = old_q[i] if i < len(old_q) and isinstance(old_q[i], dict) else {}
            questions.append({
                "question": q.title.strip(),
                "options": opts,
                "correct_answer": LETTERS[q.answer],
                "topic": prev.get("topic") or "Lịch sử",
                "explanation": q.explanation.strip(),
            })

        exams_col.update_one({"_id": e["_id"]}, {"$set": {
            "title": title,
            "deadline": deadline,
            "duration_minutes": mins,
            "questions": questions,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }})
        hub.publish(
            {"type": "exam_updated", "exam_id": str(e.get("exam_id")), "title": title, "deadline": deadline},
            roles={"student"},
        )
        return {"ok": True}

    @router.delete("/{eid}")
    def delete_exam(eid: str, user: dict = Depends(staff)):
        e = load_owned(eid, user)
        exams_col.delete_one({"_id": e["_id"]})
        write_admin_log(user, "delete_exam", None, {"exam_id": str(e.get("exam_id")), "by_role": user.get("role")})
        hub.publish({"type": "exam_deleted", "exam_id": str(e.get("exam_id"))}, roles={"student"})
        return {"ok": True}

    return router