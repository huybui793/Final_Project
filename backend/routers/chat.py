"""Trò chuyện với trợ lý AI, có nhớ ngữ cảnh theo từng cuộc trò chuyện.

POST /api/chat   {"message": "...", "chat_id": "..." (tùy chọn)}
  - Không có chat_id: bắt đầu cuộc trò chuyện mới, response trả về chat_id mới.
  - Có chat_id: vài lượt hỏi-đáp gần nhất được dùng để hiểu câu hỏi nối tiếp
    ("Ông ấy mất năm nào?" sau câu hỏi về Trần Hưng Đạo).
"""
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.config import settings
from backend.db import chats, gaps, video_notes
from backend.deps import current_user
from backend.rag.answer import Turn, answer_question
from backend.rag.store import get_knowledge_base
from backend.services import learning, rate_limit
from backend.services.topics import guess_topic

router = APIRouter(prefix="/api")


class ChatBody(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    chat_id: Optional[str] = Field(None, max_length=64)


def _history(chat_id: str) -> list[Turn]:
    messages = chats.get_messages(chat_id, last=2 * settings.chat_history_turns)
    return [Turn(m["role"], str(m.get("content") or "")) for m in messages]


def _safe_videos(videos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Video gợi ý + trạng thái ghi chú (nếu đã có) để frontend hiện nút "Học từ video này"."""
    out = []
    for v in videos:
        if not str(v.get("url", "")).startswith(("https://", "http://")):
            continue
        note = video_notes.get(v["video_id"]) if v.get("video_id") else None
        out.append({
            "title": str(v.get("title") or "Video tham khảo"),
            "url": str(v["url"]),
            "video_id": v.get("video_id"),
            "channel_id": v.get("channel_id"),
            "channel_title": v.get("channel_title", ""),
            "duration_seconds": v.get("duration_seconds"),
            "note_status": note["status"] if note else None,
        })
    return out


@router.post("/chat")
def chat(body: ChatBody, user: dict = Depends(current_user)):
    user_id = str(user["user_id"])
    rate_limit.check("chat:" + user_id, 20, 60, "gửi câu hỏi")
    question = body.message.strip()

    history: list[Turn] = []
    if body.chat_id:
        if not chats.get_chat(body.chat_id, user_id):
            raise HTTPException(404, "Không tìm thấy cuộc trò chuyện.")
        history = _history(body.chat_id)

    result = answer_question(
        get_knowledge_base(), question, owner_id=user_id,  # kho chung + kho riêng của chính người hỏi
        history=history, learner_note=learning.learner_note(user_id),
        video_ids=video_notes.pending_ids_for(user_id),   # + ghi chú video chưa duyệt chính họ đã thêm
    )
    videos = _safe_videos(result.videos)

    # Tài liệu không có câu trả lời -> ghi lại để giáo viên biết cần bổ sung gì.
    if result.kind == "videos":
        asked = result.question_used or question
        gaps.record(user_id, asked, guess_topic(asked), [
            {k: v.get(k) for k in ("video_id", "title", "url", "channel_id", "channel_title", "duration_seconds")}
            for v in videos if v.get("video_id")
        ])


    # Lỗi tạm thời (hết quota...) không lưu vào lịch sử để khỏi làm nhiễu ngữ cảnh lần sau.
    chat_id = body.chat_id
    if result.kind != "error":
        chat_id = chat_id or chats.create_chat(user_id, question)
        chats.add_message(chat_id, "user", question)
        chats.add_message(chat_id, "assistant", result.text, sources=result.sources, videos=videos)

    return {
        "answer": result.text or "Chưa có nội dung trả lời.",
        "sources": result.sources,
        "videos": videos,
        "kind": result.kind,
        "unverified": result.unverified,  # có dùng ghi chú video chưa được giáo viên duyệt
        "chat_id": chat_id,
        "time_hint": result.time_hint,  # {"years": [...], "ranges": [[từ, đến]]} -> nút "Xem trên dòng thời gian"
    }


@router.get("/chat/suggestions")
def suggestions(user: dict = Depends(current_user)):
    """Câu hỏi gợi ý cho ô chat, ưu tiên các giai đoạn học sinh hay làm sai."""
    return learning.suggestions(str(user["user_id"]))


@router.get("/chats")
def list_chats(user: dict = Depends(current_user)):
    return chats.list_chats(str(user["user_id"]))


@router.get("/chats/{chat_id}")
def get_chat(chat_id: str, user: dict = Depends(current_user)):
    chat_doc = chats.get_chat(chat_id, str(user["user_id"]))
    if not chat_doc:
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện.")
    return {**{k: v for k, v in chat_doc.items() if k != "user_id"}, "messages": chats.get_messages(chat_id)}


@router.delete("/chats/{chat_id}")
def delete_chat(chat_id: str, user: dict = Depends(current_user)):
    if not chats.delete_chat(chat_id, str(user["user_id"])):
        raise HTTPException(404, "Không tìm thấy cuộc trò chuyện.")
    return {"ok": True}
