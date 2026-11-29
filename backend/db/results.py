"""Kết quả học tập.

Có ba loại bản ghi, mỗi loại một collection:
    SCORES            một dòng cho mỗi lượt làm bài: tiêu đề, điểm, tổng số câu, ngày.
    ANSWERS           một dòng cho mỗi CÂU: chủ đề + đúng/sai -> phân tích chủ đề yếu.
    EXAM_SUBMISSIONS  bài nộp của bài được giao: đáp án đã chọn, số lần rời tab.
"""
from typing import Any, Iterable, Optional

from backend.db.mongo import ANSWERS, EXAM_SUBMISSIONS, SCORES, collection
from backend.utils.time import now_iso


# ------------------------------------------------------------ điểm từng lượt
def save_score(user_id: str, title: str, score: int, total: int, exam_id: Optional[str] = None) -> dict[str, Any]:
    """Lưu điểm. Với bài được giao (exam_id có giá trị), nộp lần hai ném DuplicateKeyError."""
    row = {"title": title, "score": score, "total": total, "date": now_iso()}
    collection(SCORES).insert_one({"user_id": user_id, "exam_id": exam_id, **row})
    return row


def recent_scores(user_id: str, limit: int = 50) -> list[dict[str, Any]]:
    rows = collection(SCORES).find({"user_id": user_id}, {"_id": 0, "user_id": 0}).sort("_id", -1).limit(limit)
    return list(rows)


def done_exam_ids(user_id: str) -> set[str]:
    rows = collection(SCORES).find({"user_id": user_id, "exam_id": {"$ne": None}}, {"exam_id": 1})
    return {str(r["exam_id"]) for r in rows}


def exam_scores(exam_ids: Optional[Iterable[str]] = None) -> list[dict[str, Any]]:
    """Điểm của các bài được giao (tổng số câu > 0). exam_ids=None: mọi bài."""
    query: dict[str, Any] = {"exam_id": {"$ne": None}}
    if exam_ids is not None:
        query = {"exam_id": {"$in": list(exam_ids)}}
    return [r for r in collection(SCORES).find(query, {"_id": 0}) if (r.get("total") or 0) > 0]


def score_dates(user_ids: Optional[Iterable[str]] = None) -> list[dict[str, Any]]:
    """(user_id, date) của mọi lượt làm bài, dùng để tính số ngày học."""
    query = {} if user_ids is None else {"user_id": {"$in": list(user_ids)}}
    return list(collection(SCORES).find(query, {"_id": 0, "user_id": 1, "date": 1}))


# ------------------------------------------------------------ đúng/sai từng câu
def save_answers(user_id: str, items: list[dict[str, Any]]) -> None:
    """items: [{"topic": "...", "question": "...", "is_correct": bool}]"""
    if not items:
        return
    stamp = now_iso()
    collection(ANSWERS).insert_many([
        {"user_id": user_id, "topic": str(i["topic"]), "question": str(i.get("question", "")),
         "is_correct": bool(i["is_correct"]), "timestamp": stamp}
        for i in items
    ])


def topic_stats(user_id: str) -> list[dict[str, Any]]:
    """Số câu đã làm và số câu đúng theo từng chủ đề, nhiều câu nhất trước."""
    pipeline = [
        {"$match": {"user_id": user_id, "topic": {"$type": "string"}, "is_correct": {"$type": "bool"}}},
        {"$group": {
            "_id": "$topic",
            "total": {"$sum": 1},
            "correct": {"$sum": {"$cond": ["$is_correct", 1, 0]}},
        }},
        {"$sort": {"total": -1}},
    ]
    return [
        {"topic": r["_id"], "total": r["total"], "correct": r["correct"]}
        for r in collection(ANSWERS).aggregate(pipeline)
    ]


# ------------------------------------------------------------ bài nộp
def save_submission(exam_id: str, student_id: str, answers: dict[str, str], score: int, total: int, leaves: int) -> None:
    collection(EXAM_SUBMISSIONS).insert_one({
        "exam_id": exam_id, "student_id": student_id, "answers": answers,
        "score": score, "total": total, "leaves": leaves, "submitted_at": now_iso(),
    })


def leaves_by_exam(exam_ids: list[str]) -> dict[str, dict[str, int]]:
    """Tổng số lần rời tab và số học sinh có rời tab, theo từng bài."""
    out: dict[str, dict[str, int]] = {}
    for r in collection(EXAM_SUBMISSIONS).find({"exam_id": {"$in": exam_ids}}, {"exam_id": 1, "leaves": 1}):
        n = int(r.get("leaves") or 0)
        entry = out.setdefault(str(r.get("exam_id")), {"total": 0, "students": 0})
        entry["total"] += n
        entry["students"] += 1 if n > 0 else 0
    return out


# ------------------------------------------------------------ dọn dữ liệu
def delete_user_results(user_id: str) -> None:
    collection(SCORES).delete_many({"user_id": user_id})
    collection(ANSWERS).delete_many({"user_id": user_id})
    collection(EXAM_SUBMISSIONS).delete_many({"student_id": user_id})
    collection("practice_results").delete_many({"user_id": user_id})  # collection cũ, không còn ghi
