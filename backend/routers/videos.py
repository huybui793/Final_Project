"""Học sinh "học từ video": tạo ghi chú từ video trợ lý đã gợi ý để hỏi tiếp được ngay.

    POST /api/videos/{video_id}/learn   yêu cầu tạo ghi chú (dùng được ngay khi xong, chờ giáo viên duyệt)
    GET  /api/videos/{video_id}         trạng thái ghi chú (frontend hỏi lại mỗi vài giây)
    GET  /api/videos                    các video mình đã yêu cầu
"""
from fastapi import APIRouter, Depends, HTTPException

from backend.db import video_notes
from backend.deps import current_user
from backend.services import rate_limit
from backend.services import video_notes as service

router = APIRouter(prefix="/api/videos")


@router.post("/{video_id}/learn")
def learn(video_id: str, user: dict = Depends(current_user)):
    user_id = str(user["user_id"])
    rate_limit.check("video:" + user_id, 5, 3600, "tạo ghi chú video")
    return service.request(user_id, video_id)


@router.get("/{video_id}")
def status(video_id: str, user: dict = Depends(current_user)):
    note = video_notes.get(video_id)
    if not note or str(user["user_id"]) not in (note.get("requested_by") or []):
        raise HTTPException(404, "Không tìm thấy ghi chú video.")
    return service.public(note)


@router.get("")
def mine(user: dict = Depends(current_user)):
    return [service.public(n) for n in video_notes.list_for_user(str(user["user_id"]))]
