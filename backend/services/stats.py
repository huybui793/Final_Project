"""Các phép tính thống kê dùng chung cho trang quản trị và trang quản lý bài."""
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Iterable, Optional

from backend.db import results
from backend.utils.time import created_at, parse_iso, today_vn, vn_day

PASS_PERCENT = 50


def percent(row: dict[str, Any]) -> float:
    return (row.get("score") or 0) / row["total"] * 100


def average(values: Iterable[float]) -> Optional[int]:
    values = list(values)
    return round(sum(values) / len(values)) if values else None


def histogram(percents: list[int]) -> list[dict[str, Any]]:
    """Phân bố điểm thành 10 mức: 0–9, 10–19, ..., 90–100."""
    counts = [0] * 10
    for p in percents:
        counts[max(0, min(9, int(p) // 10))] += 1
    return [
        {"label": f"{i * 10}–{100 if i == 9 else i * 10 + 9}", "count": c, "low": i < 5, "high": i >= 8}
        for i, c in enumerate(counts)
    ]


def latest_scores(exam_ids: Optional[Iterable[str]] = None) -> dict[tuple[str, str], dict[str, Any]]:
    """Kết quả MỚI NHẤT của mỗi cặp (học sinh, bài).

    Hiện mỗi học sinh chỉ nộp được một lần, nhưng dữ liệu cũ có thể có nhiều lần nộp.
    """
    latest: dict[tuple[str, str], dict[str, Any]] = {}
    for row in results.exam_scores(exam_ids):
        key = (str(row["user_id"]), str(row["exam_id"]))
        old = latest.get(key)
        if old is None or str(row.get("date") or "") > str(old.get("date") or ""):
            latest[key] = row
    return latest


def study_days(user_ids: Optional[Iterable[str]] = None) -> dict[str, set[str]]:
    """Các ngày (giờ VN) mà mỗi người có làm bài: cả bài được giao lẫn luyện tập."""
    days: dict[str, set[str]] = defaultdict(set)
    for row in results.score_dates(user_ids):
        day = vn_day(row.get("date"))
        if day:
            days[str(row["user_id"])].add(day)
    return days


def streak(days: set[str]) -> int:
    """Số ngày học liên tiếp tính đến hôm nay (hoặc hôm qua, nếu hôm nay chưa học)."""
    day = today_vn()
    if day.isoformat() not in days:
        day -= timedelta(days=1)
    count = 0
    while day.isoformat() in days:
        count += 1
        day -= timedelta(days=1)
    return count


def split_assignments(student: dict[str, Any], exams: list[dict[str, Any]],
                      latest: dict[tuple[str, str], dict[str, Any]], now: datetime):
    """Chia các bài của một học sinh thành (đã làm, còn hạn chưa làm, quá hạn chưa làm)."""
    uid = str(student.get("user_id"))
    joined = parse_iso(created_at(student))
    done, pending, missed = [], [], []
    for exam in exams:
        eid = str(exam.get("exam_id"))
        title = str(exam.get("title") or "Bài kiểm tra")
        deadline = exam.get("deadline")
        end = parse_iso(deadline)
        row = latest.get((uid, eid))
        if row:
            done.append({"id": eid, "title": title, "score": row.get("score") or 0, "total": row["total"],
                         "percent": round(percent(row)), "date": str(row.get("date") or "")})
        elif end and end < now:
            if joined and end < joined:
                continue  # hạn nộp đã qua trước khi học sinh này có tài khoản
            missed.append({"id": eid, "title": title, "deadline": deadline})
        else:
            pending.append({"id": eid, "title": title, "deadline": deadline})
    done.sort(key=lambda x: x["date"], reverse=True)
    pending.sort(key=lambda x: (x["deadline"] is None, str(x["deadline"] or "")))
    missed.sort(key=lambda x: str(x["deadline"] or ""), reverse=True)
    return done, pending, missed


def exam_summary(exam_ids: list[str], student_ids: Optional[set[str]] = None) -> dict[str, dict[str, Any]]:
    """Theo từng bài: số học sinh đã nộp và điểm trung bình (%)."""
    by_exam: dict[str, list[float]] = defaultdict(list)
    for (uid, eid), row in latest_scores(exam_ids).items():
        if student_ids is None or uid in student_ids:
            by_exam[eid].append(percent(row))
    return {eid: {"submitted": len(p), "avg_percent": average(p)} for eid, p in by_exam.items()}
