"""API quản trị: tài khoản, bài kiểm tra, thống kê."""
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import is_valid_email, validate_password
from database.database import (
    db,
    exam_submissions_col,
    exams_col,
    practice_results_col,
    quiz_results_col,
    register_user,
    write_admin_log,
)
from core.realtime import hub

try:
    from database.database import users_col  # tên biến phổ biến trong database.py
except ImportError:
    users_col = db["users"]

results_col = db["learning_results"]
ROLES = ("student", "teacher", "admin")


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


class ExamPatch(BaseModel):
    title: Optional[str] = Field(None, max_length=200)
    deadline: Optional[str] = None
    clear_deadline: bool = False
    duration_minutes: Optional[int] = None
    clear_duration: bool = False


def _created(doc: dict[str, Any]) -> Optional[str]:
    raw = doc.get("created_at")
    if raw:
        return str(raw)
    try:
        return doc["_id"].generation_time.isoformat()
    except Exception:
        return None


def _parse_dt(raw: Any) -> Optional[datetime]:
    if not raw:
        return None
    try:
        d = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _pct(r: dict[str, Any]) -> float:
    return (r.get("score") or 0) / r["total"] * 100


def _avg(vals: list[float]) -> Optional[int]:
    return round(sum(vals) / len(vals)) if vals else None


def _public_user(u: dict[str, Any]) -> dict[str, Any]:
    # Chỉ trả các trường an toàn, không bao giờ trả mật khẩu
    return {
        "id": str(u.get("user_id")),
        "name": str(u.get("name") or ""),
        "email": str(u.get("email") or ""),
        "role": str(u.get("role") or "student"),
        "is_active": u.get("is_active", True) is not False,
        "created_at": _created(u),
    }


def _student_results(student_ids: set[str], exam_ids: set[str]) -> list[dict[str, Any]]:
    """Kết quả bài kiểm tra của học sinh, chỉ tính các bài còn tồn tại."""
    return [
        r for r in results_col.find({"exam_id": {"$ne": None}}, {"_id": 0})
        if (r.get("total") or 0) > 0
        and str(r.get("user_id")) in student_ids
        and str(r.get("exam_id")) in exam_ids
    ]


def _exam_stats(results: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    stats: dict[str, dict[str, Any]] = {}
    for r in results:
        s = stats.setdefault(str(r["exam_id"]), {"users": set(), "pcts": []})
        s["users"].add(str(r["user_id"]))
        s["pcts"].append(_pct(r))
    return stats


def build_router(current_user, on_user_deleted=None) -> APIRouter:
    router = APIRouter(prefix="/api/admin")

    def require_admin(user: dict = Depends(current_user)):
        if user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Không có quyền truy cập.")
        return user

    def people():
        users = list(users_col.find({}))
        name_of = {str(u.get("user_id")): str(u.get("name") or "") for u in users}
        student_ids = {
            str(u.get("user_id")) for u in users if (u.get("role") or "student") == "student"
        }
        return users, name_of, student_ids

    # ------------------------------------------------------------ Tổng quan
    @router.get("/overview")
    def overview(admin: dict = Depends(require_admin)):
        users, name_of, student_ids = people()
        by_role = {"student": 0, "teacher": 0, "admin": 0}
        for u in users:
            r = u.get("role") or "student"
            if r in by_role:
                by_role[r] += 1

        exams = list(exams_col.find({}).sort("_id", -1))
        title_of = {str(e.get("exam_id")): str(e.get("title") or "Bài kiểm tra") for e in exams}
        now = datetime.now(timezone.utc)
        closed = 0
        for e in exams:
            d = _parse_dt(e.get("deadline"))
            if d and d < now:
                closed += 1

        results = _student_results(student_ids, set(title_of))
        participating = {str(r["user_id"]) for r in results}
        stats = _exam_stats(results)

        per_user: dict[str, list[float]] = defaultdict(list)
        for r in results:
            per_user[str(r["user_id"])].append(_pct(r))
        ranked = [
            {"name": name_of.get(u, ""), "avg_percent": _avg(v), "exams_done": len(v)}
            for u, v in per_user.items()
        ]
        top = sorted(ranked, key=lambda x: -x["avg_percent"])[:5]
        struggling = sorted(
            [x for x in ranked if x["avg_percent"] < 50], key=lambda x: x["avg_percent"]
        )[:5]

        buckets = [("Dưới 50%", 0, 50), ("50–64%", 50, 65), ("65–79%", 65, 80), ("80–100%", 80, 101)]
        distribution = [
            {"label": label, "count": sum(1 for r in results if lo <= _pct(r) < hi)}
            for label, lo, hi in buckets
        ]

        per_day: dict[str, int] = defaultdict(int)
        for r in results:
            per_day[str(r.get("date") or "")[:10]] += 1
        today = date.today()
        daily = [
            {"date": (today - timedelta(days=i)).isoformat(),
             "count": per_day.get((today - timedelta(days=i)).isoformat(), 0)}
            for i in range(13, -1, -1)
        ]

        students_n = len(student_ids)
        exams_brief = []
        for e in exams[:8]:
            eid = str(e.get("exam_id"))
            s = stats.get(eid, {"users": set(), "pcts": []})
            exams_brief.append({
                "id": eid,
                "title": title_of[eid],
                "submitted": len(s["users"]),
                "avg_percent": _avg(s["pcts"]),
                "completion": round(len(s["users"]) / students_n * 100) if students_n else 0,
            })

        recent = [
            {
                "student": name_of.get(str(r["user_id"]), ""),
                "exam": title_of.get(str(r["exam_id"]), ""),
                "percent": round(_pct(r)),
                "date": str(r.get("date") or ""),
            }
            for r in sorted(results, key=lambda r: str(r.get("date") or ""), reverse=True)[:8]
        ]

        return {
            "users": by_role,
            "exams": {"total": len(exams), "open": len(exams) - closed, "closed": closed},
            "submissions": len(results),
            "participating": len(participating),
            "not_started": max(0, students_n - len(participating)),
            "avg_percent": _avg([_pct(r) for r in results]),
            "distribution": distribution,
            "daily": daily,
            "top": top,
            "struggling": struggling,
            "exams_brief": exams_brief,
            "recent": recent,
        }

    # ------------------------------------------------------------ Tài khoản
    @router.get("/users")
    def list_users(admin: dict = Depends(require_admin)):
        counts: dict[str, int] = defaultdict(int)
        for r in results_col.find({"exam_id": {"$ne": None}}, {"_id": 0, "user_id": 1}):
            counts[str(r["user_id"])] += 1
        rows = []
        for u in users_col.find({}):
            p = _public_user(u)
            p["exams_done"] = counts.get(p["id"], 0)
            rows.append(p)
        order = {"admin": 0, "teacher": 1, "student": 2}
        rows.sort(key=lambda x: (order.get(x["role"], 3), x["name"].lower()))
        return rows

    @router.post("/users")
    def create_user(body: NewUser, admin: dict = Depends(require_admin)):
        if body.role not in ROLES:
            raise HTTPException(status_code=400, detail="Vai trò không hợp lệ.")
        name = body.name.strip()
        email = body.email.strip().lower()
        if not name:
            raise HTTPException(status_code=422, detail="Vui lòng nhập họ và tên.")
        if not is_valid_email(email):
            raise HTTPException(status_code=422, detail="Email không đúng định dạng.")
        ok, errors = validate_password(body.password)
        if not ok:
            raise HTTPException(status_code=422, detail="; ".join(errors))
        uid = str(uuid.uuid4())
        if not register_user(uid, email, body.password, name):
            raise HTTPException(status_code=409, detail="Email này đã được đăng ký.")
        users_col.update_one({"user_id": uid}, {"$set": {"role": body.role}})
        write_admin_log(admin, "create_user", uid, {"email": email, "role": body.role})
        return {"ok": True}

    @router.patch("/users/{uid}")
    def update_user(uid: str, body: UserPatch, admin: dict = Depends(require_admin)):
        target = users_col.find_one({"user_id": uid})
        if not target:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản.")
        is_self = uid == str(admin["user_id"])
        changes: dict[str, Any] = {}

        if body.name is not None:
            name = body.name.strip()
            if not name:
                raise HTTPException(status_code=422, detail="Họ tên không được để trống.")
            changes["name"] = name
        if body.email is not None:
            email = body.email.strip().lower()
            if not is_valid_email(email):
                raise HTTPException(status_code=422, detail="Email không đúng định dạng.")
            if email != str(target.get("email") or "").lower() and users_col.find_one({"email": email}):
                raise HTTPException(status_code=409, detail="Email này đã được sử dụng.")
            changes["email"] = email
        if body.role is not None:
            if body.role not in ROLES:
                raise HTTPException(status_code=400, detail="Vai trò không hợp lệ.")
            if is_self and body.role != "admin":
                raise HTTPException(status_code=400, detail="Không thể tự hạ quyền của chính bạn.")
            changes["role"] = body.role
        if body.is_active is not None:
            if is_self and not body.is_active:
                raise HTTPException(status_code=400, detail="Không thể tự khóa tài khoản của chính bạn.")
            changes["is_active"] = body.is_active

        if not changes:
            raise HTTPException(status_code=400, detail="Không có thay đổi nào.")
        users_col.update_one({"user_id": uid}, {"$set": changes})
        details: dict[str, Any] = {"fields": sorted(changes)}
        if "role" in changes:
            details["role"] = {"from": target.get("role") or "student", "to": changes["role"]}
        if "is_active" in changes:
            details["is_active"] = changes["is_active"]
        write_admin_log(admin, "update_user", uid, details)
        return {"ok": True}

    @router.delete("/users/{uid}")
    def delete_user(uid: str, admin: dict = Depends(require_admin)):
        if uid == str(admin["user_id"]):
            raise HTTPException(status_code=400, detail="Không thể xóa chính bạn.")
        target = users_col.find_one({"user_id": uid}) or {}
        if not users_col.delete_one({"user_id": uid}).deleted_count:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản.")
        # Dọn dữ liệu học tập của tài khoản đã xóa để không để lại bản ghi mồ côi.
        results_col.delete_many({"user_id": uid})
        exam_submissions_col.delete_many({"student_id": uid})
        quiz_results_col.delete_many({"user_id": uid})
        practice_results_col.delete_many({"user_id": uid})
        if on_user_deleted:
            on_user_deleted(uid)  # vd. dọn tài liệu riêng trong kho vector
        write_admin_log(admin, "delete_user", uid, {"email": target.get("email"), "role": target.get("role")})
        return {"ok": True}

    # ------------------------------------------------------------ Bài kiểm tra
    @router.get("/exams")
    def list_exams(admin: dict = Depends(require_admin)):
        _, name_of, student_ids = people()
        exams = list(exams_col.find({}).sort("_id", -1))
        results = _student_results(student_ids, {str(e.get("exam_id")) for e in exams})
        stats = _exam_stats(results)
        students_n = len(student_ids)
        out = []
        for e in exams:
            eid = str(e.get("exam_id"))
            s = stats.get(eid, {"users": set(), "pcts": []})
            owner = e.get("created_by") or e.get("teacher_id") or e.get("creator_id")
            out.append({
                "id": eid,
                "title": str(e.get("title") or "Bài kiểm tra"),
                "created_by": name_of.get(str(owner), "—"),
                "created_at": _created(e),
                "question_count": len(e.get("questions") or []),
                "deadline": e.get("deadline"),
                "duration": e.get("duration_minutes"),
                "submitted": len(s["users"]),
                "avg_percent": _avg(s["pcts"]),
                "completion": round(len(s["users"]) / students_n * 100) if students_n else 0,
            })
        return out

    @router.patch("/exams/{eid}")
    def update_exam(eid: str, body: ExamPatch, admin: dict = Depends(require_admin)):
        if not exams_col.find_one({"exam_id": eid}, {"_id": 1}):
            raise HTTPException(status_code=404, detail="Không tìm thấy bài kiểm tra.")
        changes: dict[str, Any] = {}
        if body.title is not None:
            title = body.title.strip()
            if not title:
                raise HTTPException(status_code=422, detail="Tên bài kiểm tra không được để trống.")
            changes["title"] = title
        if body.clear_deadline:
            changes["deadline"] = None
        elif body.deadline:
            d = _parse_dt(body.deadline)
            if d is None:
                raise HTTPException(status_code=400, detail="Hạn nộp không hợp lệ.")
            changes["deadline"] = d.astimezone(timezone.utc).isoformat()
        if body.clear_duration:
            changes["duration_minutes"] = None
        elif body.duration_minutes is not None:
            if not 1 <= body.duration_minutes <= 300:
                raise HTTPException(status_code=400, detail="Thời gian làm bài phải từ 1 đến 300 phút.")
            changes["duration_minutes"] = body.duration_minutes
        if not changes:
            raise HTTPException(status_code=400, detail="Không có thay đổi nào.")
        exams_col.update_one({"exam_id": eid}, {"$set": changes})
        write_admin_log(admin, "update_exam", None, {"exam_id": eid, "fields": sorted(changes)})
        e = exams_col.find_one({"exam_id": eid}) or {}
        hub.publish(
            {"type": "exam_updated", "exam_id": eid, "title": str(e.get("title") or ""), "deadline": e.get("deadline")},
            roles={"student"},
        )
        return {"ok": True}

    @router.delete("/exams/{eid}")
    def delete_exam(eid: str, admin: dict = Depends(require_admin)):
        deleted = exams_col.delete_one({"exam_id": eid}).deleted_count
        if deleted:
            write_admin_log(admin, "delete_exam", None, {"exam_id": eid})
            hub.publish({"type": "exam_deleted", "exam_id": eid}, roles={"student"})
        if not deleted:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài kiểm tra.")
        return {"ok": True}

    @router.get("/exams/{eid}/results")
    def exam_results(eid: str, admin: dict = Depends(require_admin)):
        exam = exams_col.find_one({"exam_id": eid})
        if not exam:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài kiểm tra.")
        users, name_of, student_ids = people()
        email_of = {str(u.get("user_id")): str(u.get("email") or "") for u in users}
        active = {
            str(u.get("user_id")) for u in users
            if (u.get("role") or "student") == "student" and u.get("is_active", True) is not False
        }
        latest: dict[str, dict[str, Any]] = {}
        for r in results_col.find({"exam_id": eid}, {"_id": 0}).sort("date", -1):
            uid = str(r.get("user_id"))
            if uid in student_ids and uid not in latest and (r.get("total") or 0) > 0:
                latest[uid] = r
        submitted = sorted(
            [
                {
                    "id": uid, "name": name_of.get(uid, ""), "email": email_of.get(uid, ""),
                    "score": r.get("score") or 0, "total": r["total"],
                    "percent": round(_pct(r)), "date": str(r.get("date") or ""),
                }
                for uid, r in latest.items()
            ],
            key=lambda x: -x["percent"],
        )
        missing = sorted(
            [{"id": uid, "name": name_of.get(uid, ""), "email": email_of.get(uid, "")}
             for uid in active if uid not in latest],
            key=lambda x: x["name"].lower(),
        )
        return {
            "title": str(exam.get("title") or "Bài kiểm tra"),
            "question_count": len(exam.get("questions") or []),
            "submitted": submitted,
            "missing": missing,
        }

    return router