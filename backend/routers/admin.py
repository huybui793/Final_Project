"""Trang quản trị: tổng quan, tài khoản, bài kiểm tra (chỉ admin)."""
import logging
from collections import defaultdict
from datetime import timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.db import chats, exams, gaps, results, users, video_notes
from backend.db.audit import write_audit_log
from backend.deps import require_admin
from backend.routers.documents import delete_all_private
from backend.security import ROLES, is_valid_email, normalize_email, password_problems
from backend.services import exam_rules
from backend.services.realtime import hub
from backend.services.stats import average, latest_scores, percent
from backend.utils.time import created_at, now, parse_iso, today_vn, vn_day

router = APIRouter(prefix="/api/admin")
log = logging.getLogger(__name__)

SCORE_BUCKETS = [("Dưới 50%", 0, 50), ("50–64%", 50, 65), ("65–79%", 65, 80), ("80–100%", 80, 101)]


def _student_scores(exam_ids: set[str]) -> list[dict[str, Any]]:
    """Kết quả của HỌC SINH ở các bài còn tồn tại (giáo viên làm thử không tính)."""
    student_ids = {str(u["user_id"]) for u in users.list_students()}
    return [row for (uid, eid), row in latest_scores(exam_ids).items() if uid in student_ids]


# ============================================================ tổng quan
@router.get("/overview")
def overview(admin: dict = Depends(require_admin)):
    all_users = users.list_users()
    names = {str(u["user_id"]): str(u.get("name") or "") for u in all_users}
    by_role = {role: 0 for role in ROLES}
    for u in all_users:
        if users.role_of(u) in by_role:
            by_role[users.role_of(u)] += 1
    students_n = by_role["student"]

    exam_rows = exams.list_exams()
    titles = {str(e.get("exam_id")): str(e.get("title") or "Bài kiểm tra") for e in exam_rows}
    closed = sum(1 for e in exam_rows if (d := parse_iso(e.get("deadline"))) and d < now())

    scores = _student_scores(set(titles))
    per_user: dict[str, list[float]] = defaultdict(list)
    per_exam: dict[str, list[float]] = defaultdict(list)
    per_day: dict[str, int] = defaultdict(int)
    for row in scores:
        per_user[str(row["user_id"])].append(percent(row))
        per_exam[str(row["exam_id"])].append(percent(row))
        per_day[vn_day(row.get("date")) or ""] += 1

    ranked = [{"name": names.get(uid, ""), "avg_percent": average(p), "exams_done": len(p)}
              for uid, p in per_user.items()]
    today = today_vn()
    days = [(today - timedelta(days=i)).isoformat() for i in range(13, -1, -1)]

    return {
        "users": by_role,
        "exams": {"total": len(exam_rows), "open": len(exam_rows) - closed, "closed": closed},
        "submissions": len(scores),
        "participating": len(per_user),
        "not_started": max(0, students_n - len(per_user)),
        "avg_percent": average(percent(r) for r in scores),
        "distribution": [
            {"label": label, "count": sum(1 for r in scores if lo <= percent(r) < hi)}
            for label, lo, hi in SCORE_BUCKETS
        ],
        "daily": [{"date": d, "count": per_day.get(d, 0)} for d in days],
        "top": sorted(ranked, key=lambda x: -x["avg_percent"])[:5],
        "struggling": sorted([x for x in ranked if x["avg_percent"] < 50], key=lambda x: x["avg_percent"])[:5],
        "exams_brief": [
            {
                "id": eid,
                "title": titles[eid],
                "submitted": len(per_exam.get(eid, [])),
                "avg_percent": average(per_exam.get(eid, [])),
                "completion": round(len(per_exam.get(eid, [])) / students_n * 100) if students_n else 0,
            }
            for eid in (str(e.get("exam_id")) for e in exam_rows[:8])
        ],
        "recent": [
            {"student": names.get(str(r["user_id"]), ""), "exam": titles.get(str(r["exam_id"]), ""),
             "percent": round(percent(r)), "date": str(r.get("date") or "")}
            for r in sorted(scores, key=lambda r: str(r.get("date") or ""), reverse=True)[:8]
        ],
    }


# ============================================================ tài khoản
class NewUser(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)
    role: str = "teacher"


class UserPatch(BaseModel):
    name: Optional[str] = Field(None, max_length=100)
    email: Optional[str] = Field(None, max_length=254)
    role: Optional[str] = None
    is_active: Optional[bool] = None


def _public_user(u: dict[str, Any], exams_done: int) -> dict[str, Any]:
    return {
        "id": str(u.get("user_id")),
        "name": str(u.get("name") or ""),
        "email": str(u.get("email") or ""),
        "role": users.role_of(u),
        "is_active": users.is_active(u),
        "created_at": created_at(u),
        "exams_done": exams_done,
    }


@router.get("/users")
def list_users(admin: dict = Depends(require_admin)):
    done: dict[str, int] = defaultdict(int)
    for row in results.exam_scores():
        done[str(row["user_id"])] += 1
    rows = [_public_user(u, done.get(str(u.get("user_id")), 0)) for u in users.list_users()]
    order = {"admin": 0, "teacher": 1, "student": 2}
    rows.sort(key=lambda x: (order.get(x["role"], 3), x["name"].lower()))
    return rows


@router.post("/users")
def create_user(body: NewUser, admin: dict = Depends(require_admin)):
    if body.role not in ROLES:
        raise HTTPException(400, "Vai trò không hợp lệ.")
    email = normalize_email(body.email)
    if not body.name.strip():
        raise HTTPException(422, "Vui lòng nhập họ và tên.")
    if not is_valid_email(email):
        raise HTTPException(422, "Email không đúng định dạng.")
    problems = password_problems(body.password)
    if problems:
        raise HTTPException(422, "; ".join(problems))
    user_id = users.create_user(email, body.password, body.name, role=body.role)
    if not user_id:
        raise HTTPException(409, "Email này đã được đăng ký.")
    write_audit_log(admin, "create_user", user_id, {"email": email, "role": body.role})
    return {"ok": True}


@router.patch("/users/{user_id}")
def update_user(user_id: str, body: UserPatch, admin: dict = Depends(require_admin)):
    target = users.get_user(user_id)
    if not target:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    is_self = user_id == str(admin["user_id"])
    changes: dict[str, Any] = {}

    if body.name is not None:
        if not body.name.strip():
            raise HTTPException(422, "Họ tên không được để trống.")
        changes["name"] = body.name.strip()
    if body.email is not None:
        email = normalize_email(body.email)
        if not is_valid_email(email):
            raise HTTPException(422, "Email không đúng định dạng.")
        if users.email_taken(email, except_user_id=user_id):
            raise HTTPException(409, "Email này đã được sử dụng.")
        changes["email"] = email
    if body.role is not None:
        if body.role not in ROLES:
            raise HTTPException(400, "Vai trò không hợp lệ.")
        if is_self and body.role != "admin":
            raise HTTPException(400, "Không thể tự hạ quyền của chính bạn.")
        changes["role"] = body.role
    if body.is_active is not None:
        if is_self and not body.is_active:
            raise HTTPException(400, "Không thể tự khóa tài khoản của chính bạn.")
        changes["is_active"] = body.is_active
    if not changes:
        raise HTTPException(400, "Không có thay đổi nào.")

    users.update_user(user_id, changes)
    details: dict[str, Any] = {"fields": sorted(changes)}
    if "role" in changes:
        details["role"] = {"from": users.role_of(target), "to": changes["role"]}
    if "is_active" in changes:
        details["is_active"] = changes["is_active"]
    write_audit_log(admin, "update_user", user_id, details)
    if "role" in changes or "is_active" in changes:
        # Trình duyệt của người đó đang mở sẽ kiểm tra lại phiên ngay (bị khóa -> đăng xuất, đổi vai trò -> đổi menu).
        hub.publish({"type": "session_changed"}, user_ids={user_id})
    return {"ok": True}


@router.delete("/users/{user_id}")
def delete_user(user_id: str, admin: dict = Depends(require_admin)):
    if user_id == str(admin["user_id"]):
        raise HTTPException(400, "Không thể xóa chính bạn.")
    target = users.get_user(user_id) or {}
    hub.publish({"type": "session_changed"}, user_ids={user_id})
    if not users.delete_user(user_id):
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    # Dọn mọi dữ liệu của tài khoản để không để lại bản ghi mồ côi.
    results.delete_user_results(user_id)
    exams.delete_user_attempts(user_id)
    chats.delete_user_chats(user_id)
    gaps.delete_user_gaps(user_id)
    video_notes.remove_requester_everywhere(user_id)
    try:
        delete_all_private(user_id)
    except Exception:  # noqa: BLE001  (lỗi kho vector không được làm hỏng việc xóa tài khoản)
        log.exception("Không dọn được tài liệu riêng của %s", user_id)
    write_audit_log(admin, "delete_user", user_id, {"email": target.get("email"), "role": target.get("role")})
    return {"ok": True}


# ============================================================ bài kiểm tra
class ExamPatch(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    deadline: Optional[str] = None
    clear_deadline: bool = False
    duration_minutes: Optional[int] = None
    clear_duration: bool = False


def _get_exam(exam_id: str) -> dict[str, Any]:
    exam = exams.get_exam(exam_id)
    if not exam:
        raise HTTPException(404, "Không tìm thấy bài kiểm tra.")
    return exam


@router.get("/exams")
def list_exams(admin: dict = Depends(require_admin)):
    names = users.names_by_id()
    students_n = len(users.list_students())
    rows = exams.list_exams()
    per_exam: dict[str, list[float]] = defaultdict(list)
    for row in _student_scores({str(e.get("exam_id")) for e in rows}):
        per_exam[str(row["exam_id"])].append(percent(row))
    out = []
    for e in rows:
        eid = str(e.get("exam_id"))
        pcts = per_exam.get(eid, [])
        out.append({
            "id": eid,
            "title": str(e.get("title") or "Bài kiểm tra"),
            "created_by": names.get(exams.owner_of(e) or "", "—"),
            "created_at": created_at(e),
            "question_count": len(e.get("questions") or []),
            "deadline": e.get("deadline"),
            "duration": e.get("duration_minutes"),
            "submitted": len(pcts),
            "avg_percent": average(pcts),
            "completion": round(len(pcts) / students_n * 100) if students_n else 0,
        })
    return out


@router.patch("/exams/{exam_id}")
def update_exam(exam_id: str, body: ExamPatch, admin: dict = Depends(require_admin)):
    exam = _get_exam(exam_id)
    changes: dict[str, Any] = {}
    if body.title is not None:
        changes["title"] = exam_rules.check_title(body.title)
    if body.clear_deadline:
        changes["deadline"] = None
    elif body.deadline:
        changes["deadline"] = exam_rules.check_deadline(body.deadline, previous=exam.get("deadline"))
    if body.clear_duration or body.duration_minutes is not None:
        # Cùng quy tắc với trang của giáo viên: bài "test" không được bỏ thời gian làm bài.
        minutes = None if body.clear_duration else body.duration_minutes
        changes["duration_minutes"] = exam_rules.check_duration(minutes, exams.mode_of(exam))
    if not changes:
        raise HTTPException(400, "Không có thay đổi nào.")

    exams.update_exam(exam, changes)
    write_audit_log(admin, "update_exam", None, {"exam_id": exam_id, "fields": sorted(changes)})
    hub.publish({"type": "exam_updated", "exam_id": exam_id,
                 "title": changes.get("title", exam.get("title") or ""),
                 "deadline": changes.get("deadline", exam.get("deadline"))}, roles={"student"})
    return {"ok": True}


@router.delete("/exams/{exam_id}")
def delete_exam(exam_id: str, admin: dict = Depends(require_admin)):
    exams.delete_exam(_get_exam(exam_id))
    write_audit_log(admin, "delete_exam", None, {"exam_id": exam_id})
    hub.publish({"type": "exam_deleted", "exam_id": exam_id}, roles={"student"})
    return {"ok": True}


@router.get("/exams/{exam_id}/results")
def exam_results(exam_id: str, admin: dict = Depends(require_admin)):
    """Ai đã nộp (kèm điểm) và học sinh nào chưa nộp."""
    exam = _get_exam(exam_id)
    students = {str(u["user_id"]): u for u in users.list_students()}
    submitted = []
    for (uid, _), row in latest_scores([exam_id]).items():
        if uid in students:
            s = students[uid]
            submitted.append({
                "id": uid, "name": str(s.get("name") or ""), "email": str(s.get("email") or ""),
                "score": row.get("score") or 0, "total": row["total"],
                "percent": round(percent(row)), "date": str(row.get("date") or ""),
            })
    done = {row["id"] for row in submitted}
    missing = [
        {"id": uid, "name": str(s.get("name") or ""), "email": str(s.get("email") or "")}
        for uid, s in students.items() if users.is_active(s) and uid not in done
    ]
    return {
        "title": str(exam.get("title") or "Bài kiểm tra"),
        "question_count": len(exam.get("questions") or []),
        "submitted": sorted(submitted, key=lambda x: -x["percent"]),
        "missing": sorted(missing, key=lambda x: x["name"].lower()),
    }
