"""Ghi chú tư liệu tạo từ video YouTube, và danh sách kênh tin cậy.

    video_notes {
        video_id, url, title, channel_id, channel_title, duration_seconds,
        status: "processing" | "pending" | "approved" | "rejected" | "failed",
        topic, summary, points: [{"time": "03:20", "text": "..."}],
        requested_by: [user_id], request_count,
        created_at, updated_at, reviewed_by, reviewed_at, review_note, error
    }
    trusted_channels {channel_id, title, added_by, added_at}

Trạng thái:
    processing  Gemini đang xem video
    pending     đã có ghi chú, NGƯỜI YÊU CẦU dùng được ngay, chờ giáo viên duyệt
    approved    đã duyệt (hoặc video thuộc kênh tin cậy): vào kho chung, mọi người dùng được
    rejected    giáo viên từ chối (kèm lý do): ghi chú bị gỡ khỏi kho
    failed      không tạo được ghi chú (lỗi API, video không phải nội dung lịch sử...)
"""
from typing import Any, Optional

from pymongo.errors import DuplicateKeyError

from backend.db.mongo import collection
from backend.utils.time import now_iso

VIDEO_NOTES = "video_notes"
TRUSTED_CHANNELS = "trusted_channels"


def _notes():
    return collection(VIDEO_NOTES)


def get(video_id: str) -> Optional[dict[str, Any]]:
    return _notes().find_one({"video_id": video_id}, {"_id": 0})


def create(video: dict[str, Any], user_id: str) -> bool:
    """Tạo ghi chú mới ở trạng thái processing. False nếu video đã có (request đồng thời)."""
    stamp = now_iso()
    try:
        _notes().insert_one({
            "video_id": video["video_id"], "url": video["url"], "title": video.get("title", ""),
            "channel_id": video.get("channel_id"), "channel_title": video.get("channel_title", ""),
            "duration_seconds": video.get("duration_seconds"),
            "status": "processing", "topic": None, "summary": "", "points": [],
            "requested_by": [user_id], "request_count": 1,
            "created_at": stamp, "updated_at": stamp,
            "reviewed_by": None, "reviewed_at": None, "review_note": "", "error": None,
        })
    except DuplicateKeyError:
        return False
    return True


def add_requester(video_id: str, user_id: str) -> None:
    _notes().update_one(
        {"video_id": video_id, "requested_by": {"$ne": user_id}},
        {"$push": {"requested_by": user_id}, "$inc": {"request_count": 1}},
    )


def update(video_id: str, **changes: Any) -> None:
    _notes().update_one({"video_id": video_id}, {"$set": {**changes, "updated_at": now_iso()}})


def pending_ids_for(user_id: str) -> list[str]:
    """Video chưa duyệt mà người này đã yêu cầu -> họ được truy xuất ghi chú của chúng."""
    rows = _notes().find({"status": "pending", "requested_by": user_id}, {"video_id": 1})
    return [r["video_id"] for r in rows]


def list_for_user(user_id: str) -> list[dict[str, Any]]:
    return list(_notes().find({"requested_by": user_id}, {"_id": 0, "requested_by": 0}).sort("updated_at", -1))


def review_queue(status: str = "pending") -> list[dict[str, Any]]:
    """Hàng chờ duyệt: video được nhiều học sinh cần nhất lên đầu."""
    rows = _notes().find({"status": status}, {"_id": 0, "requested_by": 0})
    return sorted(rows, key=lambda r: (-int(r.get("request_count") or 0), str(r.get("created_at"))))


def remove_requester_everywhere(user_id: str) -> None:
    _notes().update_many({"requested_by": user_id}, {"$pull": {"requested_by": user_id}})


# ------------------------------------------------------------ kênh tin cậy
def _channels():
    return collection(TRUSTED_CHANNELS)


def is_trusted_channel(channel_id: Optional[str]) -> bool:
    return bool(channel_id) and _channels().count_documents({"channel_id": channel_id}, limit=1) > 0


def list_channels() -> list[dict[str, Any]]:
    return list(_channels().find({}, {"_id": 0}).sort("added_at", -1))


def add_channel(channel_id: str, title: str, added_by: str) -> bool:
    try:
        _channels().insert_one({"channel_id": channel_id, "title": title, "added_by": added_by, "added_at": now_iso()})
    except DuplicateKeyError:
        return False
    return True


def remove_channel(channel_id: str) -> bool:
    return _channels().delete_one({"channel_id": channel_id}).deleted_count > 0
