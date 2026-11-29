"""Trang quản trị: theo dõi học sinh, phân tích điểm, các mục "cần chú ý"."""
from collections import defaultdict
from datetime import timedelta
from statistics import median
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from backend.db import exams, results, users
from backend.deps import require_admin
from backend.services import learning
from backend.services.stats import (
    PASS_PERCENT, average, histogram, latest_scores, percent, split_assignments, streak, study_days,
)
from backend.utils.time import now, parse_iso, today_vn, vn_day

router = APIRouter(prefix="/api/admin")

STUDY_DAY_BUCKETS = [("0 ngày", 0, 0), ("1–2", 1, 2), ("3–5", 3, 5), ("6–10", 6, 10), ("11+", 11, 10**9)]


def _assigned_exams() -> list[dict[str, Any]]:
    return [e for e in exams.list_exams() if e.get("questions")]


def _title(exam: dict[str, Any]) -> str:
    return str(exam.get("title") or "Bài kiểm tra")


@router.get("/students")
def list_students(admin: dict = Depends(require_admin)):
    exam_rows, latest, days, moment = _assigned_exams(), latest_scores(), study_days(), now()
    rows = []
    for s in users.list_students():
        uid = str(s.get("user_id"))
        done, pending, missed = split_assignments(s, exam_rows, latest, moment)
        rows.append({
            "id": uid,
            "name": str(s.get("name") or ""),
            "email": str(s.get("email") or ""),
            "is_active": users.is_active(s),
            "done": len(done),
            "pending": len(pending),
            "missed": len(missed),
            "avg_percent": average(x["percent"] for x in done),
            "last_submit": done[0]["date"] if done else None,
            "study_days": len(days.get(uid, ())),
        })
    # Học sinh bỏ lỡ nhiều bài nhất lên đầu.
    rows.sort(key=lambda r: (-r["missed"], -r["pending"], r["name"].lower()))
    return rows


@router.get("/students/{user_id}")
def student_detail(user_id: str, admin: dict = Depends(require_admin)):
    s = users.get_user_record(user_id)
    if not s or users.role_of(s) != "student":
        raise HTTPException(404, "Không tìm thấy học sinh.")
    done, pending, missed = split_assignments(s, _assigned_exams(), latest_scores(), now())

    per_day: dict[str, int] = defaultdict(int)
    dates = results.score_dates([user_id])
    for row in dates:
        day = vn_day(row.get("date"))
        if day:
            per_day[day] += 1
    days = set(per_day)

    # Lịch hoạt động 12 tuần, mỗi cột bắt đầu từ thứ Hai.
    today = today_vn()
    day = today - timedelta(days=today.weekday() + 77)
    activity = []
    while day <= today:
        activity.append({"date": day.isoformat(), "count": per_day.get(day.isoformat(), 0)})
        day += timedelta(days=1)

    return {
        "id": user_id,
        "name": str(s.get("name") or ""),
        "email": str(s.get("email") or ""),
        "is_active": users.is_active(s),
        "avg_percent": average(x["percent"] for x in done),
        "study_days": len(days),
        "streak": streak(days),
        "attempts": len(dates),
        "first_activity": min(days) if days else None,
        "last_activity": max(days) if days else None,
        "distribution": histogram([x["percent"] for x in done]),
        "activity": activity,
        "trend": [{"title": x["title"], "percent": x["percent"], "date": x["date"]}
                  for x in sorted(done, key=lambda x: x["date"])][-12:],
        "done": done,
        "pending": pending,
        "missed": missed,
        # Mới: tỉ lệ đúng theo giai đoạn lịch sử, để giáo viên biết học sinh yếu ở đâu.
        "topics": learning.topic_progress(user_id),
        "weak_topics": learning.weak_topics(user_id),
    }


@router.get("/analytics")
def analytics(exam_id: str = "", admin: dict = Depends(require_admin)):
    exam_rows = _assigned_exams()
    valid = {str(e.get("exam_id")) for e in exam_rows}
    if exam_id and exam_id not in valid:
        raise HTTPException(404, "Không tìm thấy bài kiểm tra.")
    students = users.list_students()
    student_ids = {str(s.get("user_id")) for s in students}

    pcts = [
        round(percent(row)) for (uid, eid), row in latest_scores().items()
        if uid in student_ids and eid in valid and (not exam_id or eid == exam_id)
    ]
    days = study_days(student_ids)
    active = [str(s.get("user_id")) for s in students if users.is_active(s)]
    counts = [len(days.get(uid, ())) for uid in active]

    per_day: dict[str, set[str]] = defaultdict(set)
    for uid in active:
        for d in days.get(uid, ()):
            per_day[d].add(uid)
    today = today_vn()
    last_30 = [(today - timedelta(days=i)).isoformat() for i in range(29, -1, -1)]

    return {
        "exams": [{"id": str(e.get("exam_id")), "title": _title(e)} for e in exam_rows],
        "scope": {
            "count": len(pcts),
            "avg": average(pcts),
            "median": round(median(pcts)) if pcts else None,
            "min": min(pcts) if pcts else None,
            "max": max(pcts) if pcts else None,
            "pass_rate": round(sum(1 for p in pcts if p >= PASS_PERCENT) / len(pcts) * 100) if pcts else None,
        },
        "distribution": histogram(pcts),
        "study_days": {
            "buckets": [{"label": label, "count": sum(1 for c in counts if lo <= c <= hi)}
                        for label, lo, hi in STUDY_DAY_BUCKETS],
            "avg": round(sum(counts) / len(counts), 1) if counts else None,
            "students": len(counts),
        },
        "daily_active": [{"date": d, "count": len(per_day.get(d, ()))} for d in last_30],
    }


@router.get("/insights")
def insights(admin: dict = Depends(require_admin)):
    exam_rows, latest, moment = _assigned_exams(), latest_scores(), now()
    all_students = users.list_students()
    active = [s for s in all_students if users.is_active(s)]
    active_ids = {str(s.get("user_id")) for s in active}

    done_n = expected = missed_total = caught_up = 0
    most_missed, low, never = [], [], []
    pending_by_exam: dict[str, int] = defaultdict(int)
    for s in active:
        uid, name = str(s.get("user_id")), str(s.get("name") or "")
        done, pending, missed = split_assignments(s, exam_rows, latest, moment)
        done_n += len(done)
        expected += len(done) + len(pending) + len(missed)
        missed_total += len(missed)
        if exam_rows and not pending and not missed:
            caught_up += 1
        if missed:
            most_missed.append({"id": uid, "name": name, "missed": len(missed)})
        avg = average(x["percent"] for x in done)
        if avg is not None and avg < PASS_PERCENT:
            low.append({"id": uid, "name": name, "avg_percent": avg})
        if exam_rows and not done:
            never.append({"id": uid, "name": name})
        for p in pending:
            pending_by_exam[p["id"]] += 1

    # Bài sắp hết hạn (48 giờ tới) mà vẫn còn học sinh chưa nộp.
    closing = []
    for e in exam_rows:
        eid, end = str(e.get("exam_id")), parse_iso(e.get("deadline"))
        missing = pending_by_exam.get(eid, 0)
        if end and moment < end <= moment + timedelta(hours=48) and missing:
            closing.append({
                "id": eid, "title": _title(e), "deadline": e.get("deadline"),
                "submitted": sum(1 for (u, x) in latest if x == eid and u in active_ids),
                "missing": missing,
            })
    closing.sort(key=lambda x: str(x["deadline"]))

    # Bài khó nhất: điểm trung bình thấp nhất (cần ít nhất 2 bài để so sánh).
    student_ids = {str(s.get("user_id")) for s in all_students}
    by_exam: dict[str, list[float]] = defaultdict(list)
    for (uid, eid), row in latest.items():
        if uid in student_ids:
            by_exam[eid].append(percent(row))
    titles = {str(e.get("exam_id")): _title(e) for e in exam_rows}
    averages = [(titles[eid], average(p)) for eid, p in by_exam.items() if eid in titles and p]
    hardest = None
    if len(averages) >= 2:
        title, avg = min(averages, key=lambda z: z[1])
        hardest = {"title": title, "avg_percent": avg}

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
