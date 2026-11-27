"""Quản lý học sinh, phân tích điểm và số liệu 'cần chú ý' cho dashboard admin."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import median
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException

from core.admin_api import _avg, _created, _parse_dt, results_col, users_col
from database.database import exams_col

VN = timezone(timedelta(hours=7))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _today() -> date:
    return datetime.now(VN).date()


def _day(raw: Any) -> Optional[str]:
    """Ngày (YYYY-MM-DD, giờ Việt Nam) của một mốc thời gian."""
    s = str(raw or "")
    if len(s) < 10:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return s[:10]
    if d.tzinfo is None:
        return d.date().isoformat()
    return d.astimezone(VN).date().isoformat()


def _is_student(u: dict[str, Any]) -> bool:
    return (u.get("role") or "student") == "student"


def _percent(r: dict[str, Any]) -> int:
    return round((r.get("score") or 0) / r["total"] * 100)


def _hist(pcts: list[int]) -> list[dict[str, Any]]:
    """Phân bố điểm thành 10 mức: 0–9, 10–19, ... 90–100."""
    counts = [0] * 10
    for p in pcts:
        counts[max(0, min(9, p // 10))] += 1
    return [
        {
            "label": f"{i * 10}–{100 if i == 9 else i * 10 + 9}",
            "count": c,
            "low": i < 5,
            "high": i >= 8,
        }
        for i, c in enumerate(counts)
    ]


def _days_by_user(user_ids: Optional[set[str]] = None) -> dict[str, set[str]]:
    """Các ngày mà mỗi người có nộp bài (cả bài kiểm tra và luyện tập)."""
    query: dict[str, Any] = {} if user_ids is None else {"user_id": {"$in": list(user_ids)}}
    out: dict[str, set[str]] = defaultdict(set)
    for r in results_col.find(query, {"_id": 0, "user_id": 1, "date": 1}):
        d = _day(r.get("date"))
        if d:
            out[str(r["user_id"])].add(d)
    return out


def _streak(days: set[str]) -> int:
    """Số ngày học liên tiếp tính đến hôm nay (hoặc hôm qua nếu hôm nay chưa học)."""
    d = _today()
    if d.isoformat() not in days:
        d -= timedelta(days=1)
    n = 0
    while d.isoformat() in days:
        n += 1
        d -= timedelta(days=1)
    return n


def _latest_results() -> dict[tuple[str, str], dict[str, Any]]:
    """Kết quả mới nhất của mỗi (học sinh, bài kiểm tra)."""
    latest: dict[tuple[str, str], dict[str, Any]] = {}
    for r in results_col.find({"exam_id": {"$ne": None}}, {"_id": 0}):
        if (r.get("total") or 0) <= 0:
            continue
        key = (str(r["user_id"]), str(r["exam_id"]))
        old = latest.get(key)
        if old is None or str(r.get("date") or "") > str(old.get("date") or ""):
            latest[key] = r
    return latest


def _exams() -> list[dict[str, Any]]:
    return [e for e in exams_col.find({}).sort("_id", -1) if e.get("questions")]


def _split(student, exams, latest, now):
    """Chia các bài thành: đã làm / còn hạn chưa làm / quá hạn chưa làm."""
    uid = str(student.get("user_id"))
    joined = _parse_dt(_created(student))
    done, pending, missed = [], [], []
    for e in exams:
        eid = str(e.get("exam_id"))
        title = str(e.get("title") or "Bài kiểm tra")
        deadline = e.get("deadline")
        end = _parse_dt(deadline)
        r = latest.get((uid, eid))
        if r:
            done.append({
                "id": eid, "title": title, "score": r.get("score") or 0,
                "total": r["total"], "percent": _percent(r), "date": str(r.get("date") or ""),
            })
        elif end and end < now:
            if joined and end < joined:
                continue  # hạn nộp đã qua trước khi tài khoản này được tạo
            missed.append({"id": eid, "title": title, "deadline": deadline})
        else:
            pending.append({"id": eid, "title": title, "deadline": deadline})
    done.sort(key=lambda x: x["date"], reverse=True)
    pending.sort(key=lambda x: (x["deadline"] is None, str(x["deadline"] or "")))
    missed.sort(key=lambda x: str(x["deadline"] or ""), reverse=True)
    return done, pending, missed


def build_router(current_user) -> APIRouter:
    router = APIRouter(prefix="/api/admin")

    def require_admin(user: dict = Depends(current_user)):
        if user.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Không có quyền truy cập.")
        return user

    @router.get("/students")
    def list_students(admin: dict = Depends(require_admin)):
        exams = _exams()
        latest = _latest_results()
        days = _days_by_user()
        now = _now()
        rows = []
        for s in users_col.find({}):
            if not _is_student(s):
                continue
            uid = str(s.get("user_id"))
            done, pending, missed = _split(s, exams, latest, now)
            rows.append({
                "id": uid,
                "name": str(s.get("name") or ""),
                "email": str(s.get("email") or ""),
                "is_active": s.get("is_active", True) is not False,
                "done": len(done),
                "pending": len(pending),
                "missed": len(missed),
                "avg_percent": _avg([x["percent"] for x in done]),
                "last_submit": done[0]["date"] if done else None,
                "study_days": len(days.get(uid, ())),
            })
        rows.sort(key=lambda r: (-r["missed"], -r["pending"], r["name"].lower()))
        return rows

    @router.get("/students/{uid}")
    def student_detail(uid: str, admin: dict = Depends(require_admin)):
        s = users_col.find_one({"user_id": uid})
        if not s or not _is_student(s):
            raise HTTPException(status_code=404, detail="Không tìm thấy học sinh.")
        done, pending, missed = _split(s, _exams(), _latest_results(), _now())

        per_day: dict[str, int] = defaultdict(int)
        attempts = 0
        for r in results_col.find({"user_id": uid}, {"_id": 0, "date": 1}):
            attempts += 1
            d = _day(r.get("date"))
            if d:
                per_day[d] += 1
        study_days = set(per_day)

        # Lịch hoạt động: 12 tuần, cột bắt đầu từ thứ Hai
        today = _today()
        cur = today - timedelta(days=today.weekday() + 77)
        activity = []
        while cur <= today:
            iso = cur.isoformat()
            activity.append({"date": iso, "count": per_day.get(iso, 0)})
            cur += timedelta(days=1)

        trend = [
            {"title": x["title"], "percent": x["percent"], "date": x["date"]}
            for x in sorted(done, key=lambda x: x["date"])
        ][-12:]

        return {
            "id": uid,
            "name": str(s.get("name") or ""),
            "email": str(s.get("email") or ""),
            "is_active": s.get("is_active", True) is not False,
            "avg_percent": _avg([x["percent"] for x in done]),
            "study_days": len(study_days),
            "streak": _streak(study_days),
            "attempts": attempts,
            "first_activity": min(study_days) if study_days else None,
            "last_activity": max(study_days) if study_days else None,
            "distribution": _hist([x["percent"] for x in done]),
            "activity": activity,
            "trend": trend,
            "done": done,
            "pending": pending,
            "missed": missed,
        }

    @router.get("/analytics")
    def analytics(exam_id: str = "", admin: dict = Depends(require_admin)):
        exams = _exams()
        valid = {str(e.get("exam_id")) for e in exams}
        if exam_id and exam_id not in valid:
            raise HTTPException(status_code=404, detail="Không tìm thấy bài kiểm tra.")
        students = [s for s in users_col.find({}) if _is_student(s)]
        sids = {str(s.get("user_id")) for s in students}

        pcts = [
            _percent(r)
            for (u, x), r in _latest_results().items()
            if u in sids and x in valid and (not exam_id or x == exam_id)
        ]
        scope = {
            "count": len(pcts),
            "avg": _avg(pcts),
            "median": round(median(pcts)) if pcts else None,
            "min": min(pcts) if pcts else None,
            "max": max(pcts) if pcts else None,
            "pass_rate": round(sum(1 for p in pcts if p >= 50) / len(pcts) * 100) if pcts else None,
        }

        days = _days_by_user(sids)
        active = {str(s.get("user_id")) for s in students if s.get("is_active", True) is not False}
        counts = [len(days.get(u, ())) for u in active]
        edges = [("0 ngày", 0, 0), ("1–2", 1, 2), ("3–5", 3, 5), ("6–10", 6, 10), ("11+", 11, 10**9)]
        study_buckets = [
            {"label": label, "count": sum(1 for c in counts if lo <= c <= hi)}
            for label, lo, hi in edges
        ]

        per_day: dict[str, set[str]] = defaultdict(set)
        for u in active:
            for d in days.get(u, ()):
                per_day[d].add(u)
        today = _today()
        daily = []
        for i in range(29, -1, -1):
            iso = (today - timedelta(days=i)).isoformat()
            daily.append({"date": iso, "count": len(per_day.get(iso, ()))})

        return {
            "exams": [
                {"id": str(e.get("exam_id")), "title": str(e.get("title") or "Bài kiểm tra")}
                for e in exams
            ],
            "scope": scope,
            "distribution": _hist(pcts),
            "study_days": {
                "buckets": study_buckets,
                "avg": round(sum(counts) / len(counts), 1) if counts else None,
                "students": len(counts),
            },
            "daily_active": daily,
        }

    @router.get("/insights")
    def insights(admin: dict = Depends(require_admin)):
        exams = _exams()
        latest = _latest_results()
        now = _now()
        all_students = [s for s in users_col.find({}) if _is_student(s)]
        active = [s for s in all_students if s.get("is_active", True) is not False]

        done_n = expected = missed_total = caught_up = 0
        most_missed, low, never = [], [], []
        missing_by_exam: dict[str, int] = defaultdict(int)
        for s in active:
            uid = str(s.get("user_id"))
            name = str(s.get("name") or "")
            done, pending, missed = _split(s, exams, latest, now)
            done_n += len(done)
            expected += len(done) + len(pending) + len(missed)
            missed_total += len(missed)
            if exams and not pending and not missed:
                caught_up += 1
            if missed:
                most_missed.append({"id": uid, "name": name, "missed": len(missed)})
            avg = _avg([x["percent"] for x in done])
            if avg is not None and avg < 50:
                low.append({"id": uid, "name": name, "avg_percent": avg})
            if exams and not done:
                never.append({"id": uid, "name": name})
            for p in pending:
                missing_by_exam[p["id"]] += 1

        active_ids = {str(s.get("user_id")) for s in active}
        closing = []
        for e in exams:
            end = _parse_dt(e.get("deadline"))
            eid = str(e.get("exam_id"))
            missing = missing_by_exam.get(eid, 0)
            if end and now < end <= now + timedelta(hours=48) and missing:
                closing.append({
                    "id": eid,
                    "title": str(e.get("title") or "Bài kiểm tra"),
                    "deadline": e.get("deadline"),
                    "submitted": sum(1 for (u, x) in latest if x == eid and u in active_ids),
                    "missing": missing,
                })
        closing.sort(key=lambda x: str(x["deadline"]))

        student_ids = {str(s.get("user_id")) for s in all_students}
        pcts: dict[str, list[int]] = defaultdict(list)
        for (u, x), r in latest.items():
            if u in student_ids:
                pcts[x].append(_percent(r))
        title_of = {str(e.get("exam_id")): str(e.get("title") or "Bài kiểm tra") for e in exams}
        avgs = [(title_of[x], _avg(v)) for x, v in pcts.items() if x in title_of and v]
        hardest = None
        if len(avgs) >= 2:
            t, a = min(avgs, key=lambda z: z[1])
            hardest = {"title": t, "avg_percent": a}

        return {
            "students": len(active),
            "completion_rate": round(done_n / expected * 100) if expected else None,
            "missed_total": missed_total,
            "caught_up": caught_up,
            "closing_soon": closing[:5],
            "most_missed": sorted(most_missed, key=lambda x: -x["missed"])[:5],
            "low_scorers": sorted(low, key=lambda x: x["avg_percent"])[:5],
            "never_started": sorted(never, key=lambda x: x["name"].lower())[:8],
            "hardest": hardest,
        }

    return router