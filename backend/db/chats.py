"""Lịch sử trò chuyện với trợ lý AI.

    chats     {chat_id, user_id, title, created_at, updated_at}
    messages  {chat_id, role: "user" | "assistant", content, sources, videos, timestamp}
"""
import uuid
from typing import Any, Optional

from backend.db.mongo import CHATS, MESSAGES, collection
from backend.utils.time import created_at, now_iso

TITLE_LENGTH = 60


def create_chat(user_id: str, first_question: str) -> str:
    chat_id = uuid.uuid4().hex
    title = " ".join(first_question.split())
    if len(title) > TITLE_LENGTH:
        title = title[: TITLE_LENGTH - 1].rstrip() + "…"
    stamp = now_iso()
    collection(CHATS).insert_one({
        "chat_id": chat_id, "user_id": user_id, "title": title or "Cuộc trò chuyện mới",
        "created_at": stamp, "updated_at": stamp,
    })
    return chat_id


def get_chat(chat_id: str, user_id: str) -> Optional[dict[str, Any]]:
    """Chỉ trả về cuộc trò chuyện nếu nó thuộc về đúng người dùng này."""
    return collection(CHATS).find_one({"chat_id": chat_id, "user_id": user_id}, {"_id": 0})


def list_chats(user_id: str, limit: int = 30) -> list[dict[str, Any]]:
    """Mới cập nhật nhất trước. Cuộc trò chuyện tạo từ phiên bản cũ (Streamlit) không có
    updated_at/created_at: lấy thời điểm tạo từ ObjectId của MongoDB."""
    out = []
    for row in collection(CHATS).find({"user_id": user_id}, {"user_id": 0}):
        stamp = row.get("updated_at") or created_at(row)
        out.append({"chat_id": row["chat_id"], "title": row.get("title") or "Cuộc trò chuyện", "updated_at": stamp})
    out.sort(key=lambda r: str(r["updated_at"] or ""), reverse=True)
    return out[:limit]


def add_message(chat_id: str, role: str, content: str, sources: Optional[list[str]] = None,
                videos: Optional[list[dict[str, str]]] = None) -> None:
    stamp = now_iso()
    collection(MESSAGES).insert_one({
        "chat_id": chat_id, "role": role, "content": content,
        "sources": sources or [], "videos": videos or [], "timestamp": stamp,
    })
    collection(CHATS).update_one({"chat_id": chat_id}, {"$set": {"updated_at": stamp}})


def get_messages(chat_id: str, last: Optional[int] = None) -> list[dict[str, Any]]:
    """Tin nhắn theo thứ tự thời gian; last=N chỉ lấy N tin cuối."""
    cursor = collection(MESSAGES).find({"chat_id": chat_id}, {"_id": 0, "chat_id": 0}).sort("_id", -1)
    if last:
        cursor = cursor.limit(last)
    return list(reversed(list(cursor)))


def delete_chat(chat_id: str, user_id: str) -> bool:
    if not collection(CHATS).delete_one({"chat_id": chat_id, "user_id": user_id}).deleted_count:
        return False
    collection(MESSAGES).delete_many({"chat_id": chat_id})
    return True


def delete_user_chats(user_id: str) -> None:
    ids = [c["chat_id"] for c in collection(CHATS).find({"user_id": user_id}, {"chat_id": 1})]
    collection(MESSAGES).delete_many({"chat_id": {"$in": ids}})
    collection(CHATS).delete_many({"user_id": user_id})
