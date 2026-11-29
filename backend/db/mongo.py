"""Kết nối MongoDB (tạo một lần, dùng chung) và tạo index."""
import logging
from typing import Any, Optional

from backend.config import settings

log = logging.getLogger(__name__)

# Tên collection. Giữ nguyên tên cũ để dữ liệu đã có tiếp tục dùng được.
USERS = "users"
EXAMS = "exams"
EXAM_ATTEMPTS = "exam_attempts"        # giờ bắt đầu làm bài kiểm tra (server giữ đồng hồ)
EXAM_SUBMISSIONS = "exam_submissions"  # bài nộp: đáp án đã chọn, số lần rời tab
SCORES = "learning_results"            # điểm của mỗi lượt làm bài (bài giao + luyện tập)
ANSWERS = "quiz_results"               # đúng/sai từng câu kèm chủ đề -> phân tích chủ đề yếu
CHATS = "chats"
MESSAGES = "messages"
DOCUMENTS = "documents"                # tài liệu PDF đã nạp vào kho vector

_db: Optional[Any] = None


def get_db():
    """Database dùng chung. Kết nối được tạo ở lần gọi đầu tiên."""
    global _db
    if _db is None:
        if not settings.mongo_uri:
            raise RuntimeError("Chưa cấu hình MONGO_URI trong file .env")
        from pymongo import MongoClient

        _db = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=5000)[settings.mongo_db]
    return _db


def use_database(db) -> None:
    """Thay database (test dùng mongomock)."""
    global _db
    _db = db


def collection(name: str):
    return get_db()[name]


INDEXES: list[tuple[str, Any, dict[str, Any]]] = [
    (USERS, "email", {"unique": True}),
    (USERS, "user_id", {"unique": True}),
    (EXAMS, "exam_id", {}),
    (EXAMS, "created_by", {}),
    (EXAM_ATTEMPTS, [("exam_id", 1), ("user_id", 1)], {"unique": True}),
    (EXAM_SUBMISSIONS, [("exam_id", 1), ("student_id", 1)], {"unique": True}),
    # Mỗi học sinh chỉ có MỘT kết quả cho mỗi bài được giao. Nhờ index này việc nộp bài
    # là nguyên tử: hai request nộp cùng lúc thì chỉ một request ghi được.
    # Bài luyện tập mẫu (exam_id = None) không bị ràng buộc.
    (SCORES, [("user_id", 1), ("exam_id", 1)], {
        "unique": True,
        "partialFilterExpression": {"exam_id": {"$type": "string"}},
        "name": "uniq_user_exam",
    }),
    (ANSWERS, "user_id", {}),
    (CHATS, [("user_id", 1), ("updated_at", -1)], {}),
    (CHATS, "chat_id", {"unique": True}),
    (MESSAGES, [("chat_id", 1), ("_id", 1)], {}),
    (DOCUMENTS, [("owner_id", 1), ("file_hash", 1)], {"unique": True}),
    ("knowledge_gaps", [("resolved", 1), ("topic", 1)], {}),
    ("knowledge_gaps", [("user_id", 1), ("videos.video_id", 1)], {}),
    ("video_notes", "video_id", {"unique": True}),
    ("video_notes", [("status", 1), ("requested_by", 1)], {}),
    ("trusted_channels", "channel_id", {"unique": True}),
]


def ensure_indexes() -> None:
    """Tạo từng index riêng: một index lỗi (vd. dữ liệu cũ bị trùng) không chặn các index khác."""
    for name, keys, options in INDEXES:
        try:
            collection(name).create_index(keys, **options)
        except Exception as exc:  # noqa: BLE001
            log.warning("Không tạo được index %s trên %s: %s", keys, name, exc)
