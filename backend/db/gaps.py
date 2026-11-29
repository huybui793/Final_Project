"""Câu hỏi mà kho tài liệu chưa trả lời được ("lỗ hổng tri thức").

    knowledge_gaps  {question, topic, user_id, videos: [{video_id, title, url, ...}],
                     created_at, resolved: bool, resolved_by: None | "<user_id giáo viên>" | "video:<id>"}

Mỗi lần trợ lý phải chuyển sang gợi ý video, một dòng được ghi lại. Giáo viên xem
danh sách gộp theo giai đoạn lịch sử để biết nên bổ sung tài liệu ở đâu.
"""
from collections import defaultdict
from typing import Any, Optional

from backend.db.mongo import collection
from backend.rag.nlu import fold
from backend.utils.time import now_iso

GAPS = "knowledge_gaps"
QUESTIONS_PER_TOPIC = 10


def _gaps():
    return collection(GAPS)


def record(user_id: str, question: str, topic: str, videos: list[dict[str, Any]]) -> None:
    _gaps().insert_one({
        "question": question, "topic": topic, "user_id": user_id, "videos": videos,
        "created_at": now_iso(), "resolved": False, "resolved_by": None,
    })


def video_suggested_to(user_id: str, video_id: str) -> Optional[dict[str, Any]]:
    """Thông tin video nếu trợ lý từng gợi ý video này cho người dùng (chống gửi video tùy ý)."""
    row = _gaps().find_one({"user_id": user_id, "videos.video_id": video_id}, {"videos": 1})
    if not row:
        return None
    return next((v for v in row["videos"] if v.get("video_id") == video_id), None)


def summary(include_resolved: bool = False) -> dict[str, Any]:
    """Gộp theo giai đoạn: số lượt hỏi, số học sinh, các câu hỏi lặp lại nhiều nhất."""
    query = {} if include_resolved else {"resolved": False}
    topics: dict[str, dict[str, Any]] = {}
    for row in _gaps().find(query, {"_id": 0}):
        t = topics.setdefault(row["topic"], {"topic": row["topic"], "count": 0, "students": set(),
                                             "last_asked": "", "questions": defaultdict(lambda: {"count": 0})})
        t["count"] += 1
        t["students"].add(row["user_id"])
        t["last_asked"] = max(t["last_asked"], row["created_at"])
        q = t["questions"][fold(row["question"])]
        q["count"] += 1
        q["question"] = row["question"]
        q["last_asked"] = max(q.get("last_asked", ""), row["created_at"])

    out = []
    for t in topics.values():
        questions = sorted(t["questions"].values(), key=lambda q: (-q["count"], q["question"]))
        out.append({**t, "students": len(t["students"]), "questions": questions[:QUESTIONS_PER_TOPIC]})
    out.sort(key=lambda t: (-t["count"], t["topic"]))
    return {"total": sum(t["count"] for t in out), "topics": out}


def resolve_topic(topic: str, by: str) -> int:
    """Đánh dấu đã xử lý (vd. giáo viên đã tải thêm tài liệu cho giai đoạn này)."""
    result = _gaps().update_many({"topic": topic, "resolved": False}, {"$set": {"resolved": True, "resolved_by": by}})
    return result.modified_count


def resolve_video(video_id: str) -> int:
    """Ghi chú của video đã được duyệt -> các câu hỏi từng được gợi ý video này coi như đã có nguồn."""
    result = _gaps().update_many({"videos.video_id": video_id, "resolved": False},
                                 {"$set": {"resolved": True, "resolved_by": f"video:{video_id}"}})
    return result.modified_count


def delete_user_gaps(user_id: str) -> None:
    _gaps().delete_many({"user_id": user_id})
