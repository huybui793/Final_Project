"""Bài do giáo viên giao (collection `exams`) và giờ bắt đầu làm bài (`exam_attempts`).

Một bài trong MongoDB trông như sau:
    {
      "exam_id": "9f1c...", "title": "Kiểm tra 15 phút", "mode": "test" | "practice",
      "created_by": "<user_id giáo viên>", "created_at": "...",
      "deadline": "<ISO UTC>" | None, "duration_minutes": 15 | None,
      "questions": [{"question": "...", "options": [...], "correct_answer": "B",
                     "explanation": "...", "topic": "Nhà Trần"}]
    }
"""
import uuid
from typing import Any, Optional

from pymongo.errors import DuplicateKeyError

from backend.db.mongo import EXAM_ATTEMPTS, EXAMS, collection
from backend.utils.time import now_iso

# Dữ liệu cũ dùng nhiều tên khác nhau cho người tạo bài.
_OWNER_KEYS = ("created_by", "teacher_id", "creator_id")


def _exams():
    return collection(EXAMS)


def _id_filter(exam_id: str) -> dict[str, Any]:
    """Bài cũ có thể lưu exam_id dạng số."""
    ids: list[Any] = [exam_id]
    if exam_id.isdigit():
        ids.append(int(exam_id))
    return {"exam_id": {"$in": ids}}


def owner_of(exam: dict[str, Any]) -> Optional[str]:
    for key in _OWNER_KEYS:
        if exam.get(key):
            return str(exam[key])
    return None


def mode_of(exam: dict[str, Any]) -> str:
    return "test" if exam.get("mode") == "test" else "practice"


def create_exam(owner_id: str, title: str, mode: str, deadline: Optional[str],
                duration: Optional[int], questions: list[dict[str, Any]]) -> str:
    exam_id = uuid.uuid4().hex
    _exams().insert_one({
        "exam_id": exam_id,
        "title": title,
        "created_by": owner_id,
        "created_at": now_iso(),
        "deadline": deadline,
        "duration_minutes": duration,
        "mode": mode,
        "questions": questions,
    })
    return exam_id


def get_exam(exam_id: str) -> Optional[dict[str, Any]]:
    return _exams().find_one(_id_filter(str(exam_id)))


def list_exams(owner_id: Optional[str] = None) -> list[dict[str, Any]]:
    """Mới nhất trước. owner_id=None: mọi bài."""
    query = {} if owner_id is None else {"$or": [{key: owner_id} for key in _OWNER_KEYS]}
    return list(_exams().find(query).sort("_id", -1))


def update_exam(exam: dict[str, Any], changes: dict[str, Any]) -> None:
    _exams().update_one({"_id": exam["_id"]}, {"$set": {**changes, "updated_at": now_iso()}})


def delete_exam(exam: dict[str, Any]) -> None:
    """Xóa bài và giờ bắt đầu làm bài. Điểm đã có của học sinh được giữ lại làm lịch sử."""
    _exams().delete_one({"_id": exam["_id"]})
    collection(EXAM_ATTEMPTS).delete_many({"exam_id": str(exam.get("exam_id"))})


# ------------------------------------------------------------ giờ bắt đầu làm bài
def start_attempt(exam_id: str, user_id: str) -> str:
    """Ghi giờ bắt đầu ở lần gọi ĐẦU TIÊN; gọi lại (tải lại trang) không đặt lại đồng hồ."""
    attempts = collection(EXAM_ATTEMPTS)
    try:
        attempts.insert_one({"exam_id": exam_id, "user_id": user_id, "started_at": now_iso()})
    except DuplicateKeyError:
        pass
    return get_attempt(exam_id, user_id) or now_iso()


def get_attempt(exam_id: str, user_id: str) -> Optional[str]:
    doc = collection(EXAM_ATTEMPTS).find_one({"exam_id": exam_id, "user_id": user_id})
    return doc["started_at"] if doc else None


def delete_user_attempts(user_id: str) -> None:
    collection(EXAM_ATTEMPTS).delete_many({"user_id": user_id})
