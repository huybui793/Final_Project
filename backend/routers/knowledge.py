"""Giáo viên quản lý kho tri thức: câu hỏi chưa có tài liệu, duyệt ghi chú video, kênh tin cậy.

    GET    /api/manage/documents                 tài liệu PDF trong kho chung
    DELETE /api/manage/documents/{file_hash}     gỡ một tài liệu khỏi kho chung
    GET    /api/manage/gaps                      câu hỏi chưa trả lời được, gộp theo giai đoạn
    POST   /api/manage/gaps/resolve              đánh dấu đã bổ sung tài liệu cho một giai đoạn
    GET    /api/manage/videos?status=pending     hàng chờ duyệt (video nhiều người cần nhất trước)
    GET    /api/manage/videos/{video_id}         chi tiết + ghi chú dạng văn bản để sửa
    POST   /api/manage/videos/{video_id}/approve duyệt (có thể kèm ghi chú đã sửa) -> kho chung
    POST   /api/manage/videos/{video_id}/reject  từ chối kèm lý do -> gỡ khỏi kho
    POST   /api/manage/videos/{video_id}/regenerate  ghi chú kém -> cho Gemini xem lại video
    GET    /api/manage/channels                  kênh tin cậy
    POST   /api/manage/channels                  thêm kênh: video từ kênh này tự vào kho chung
    DELETE /api/manage/channels/{channel_id}
"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.db import documents, gaps, users, video_notes
from backend.db.audit import write_audit_log
from backend.deps import require_staff
from backend.rag.store import get_knowledge_base
from backend.services import video_notes as service

router = APIRouter(prefix="/api/manage")

STATUSES = ("processing", "pending", "approved", "rejected", "failed")


# ------------------------------------------------------------ tài liệu kho chung
# (Tải lên dùng chung route POST /api/documents: tài liệu do giáo viên/admin tải tự vào kho chung.)
@router.get("/documents")
def list_documents(user: dict = Depends(require_staff)):
    names = users.names_by_id()
    return [
        {"id": d["file_hash"], "name": d.get("name"), "pages": d.get("pages"), "indexed_at": d.get("indexed_at"),
         "uploaded_by": names.get(str(d.get("uploaded_by") or ""), "")}
        for d in documents.list_shared()
    ]


@router.delete("/documents/{file_hash}")
def delete_document(file_hash: str, user: dict = Depends(require_staff)):
    entry = next((d for d in documents.find(None, file_hash)), None)
    if not entry:
        raise HTTPException(404, "Không tìm thấy tài liệu trong kho chung.")
    get_knowledge_base().delete_file(None, file_hash, source_name=entry.get("name"))
    documents.remove(None, file_hash)
    write_audit_log(user, "delete_shared_document", None, {"file_hash": file_hash, "name": entry.get("name")})
    return {"ok": True}


# ------------------------------------------------------------ câu hỏi chưa có tài liệu
@router.get("/gaps")
def list_gaps(include_resolved: bool = False, user: dict = Depends(require_staff)):
    return gaps.summary(include_resolved=include_resolved)


class ResolveBody(BaseModel):
    topic: str = Field(min_length=1, max_length=100)


@router.post("/gaps/resolve")
def resolve_gaps(body: ResolveBody, user: dict = Depends(require_staff)):
    return {"resolved": gaps.resolve_topic(body.topic, str(user["user_id"]))}


# ------------------------------------------------------------ duyệt ghi chú video
@router.get("/videos")
def review_queue(status: str = "pending", user: dict = Depends(require_staff)):
    if status not in STATUSES:
        raise HTTPException(400, "Trạng thái không hợp lệ.")
    return [service.public(n) for n in video_notes.review_queue(status)]


@router.get("/videos/{video_id}")
def video_detail(video_id: str, user: dict = Depends(require_staff)):
    note = video_notes.get(video_id)
    if not note:
        raise HTTPException(404, "Không tìm thấy ghi chú video.")
    trusted = video_notes.is_trusted_channel(note.get("channel_id"))
    return {**service.public(note), "points_text": service.points_to_text(note.get("points") or []),
            "channel_id": note.get("channel_id"), "channel_trusted": trusted,
            "reviewed_by": note.get("reviewed_by"), "reviewed_at": note.get("reviewed_at")}


class ApproveBody(BaseModel):
    points_text: Optional[str] = Field(None, max_length=30000)  # gửi kèm nếu giáo viên đã sửa ghi chú


class RejectBody(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


@router.post("/videos/{video_id}/approve")
def approve(video_id: str, body: ApproveBody, user: dict = Depends(require_staff)):
    result = service.approve(video_id, user, body.points_text)
    write_audit_log(user, "approve_video_note", None, {"video_id": video_id, "edited": body.points_text is not None})
    return result


@router.post("/videos/{video_id}/reject")
def reject(video_id: str, body: RejectBody, user: dict = Depends(require_staff)):
    result = service.reject(video_id, user, body.reason)
    write_audit_log(user, "reject_video_note", None, {"video_id": video_id, "reason": body.reason})
    return result


@router.post("/videos/{video_id}/regenerate")
def regenerate(video_id: str, user: dict = Depends(require_staff)):
    result = service.regenerate(video_id)
    write_audit_log(user, "regenerate_video_note", None, {"video_id": video_id})
    return result


# ------------------------------------------------------------ kênh tin cậy
class ChannelBody(BaseModel):
    channel_id: str = Field(min_length=1, max_length=64)
    title: str = Field("", max_length=200)


@router.get("/channels")
def list_channels(user: dict = Depends(require_staff)):
    return video_notes.list_channels()


@router.post("/channels")
def add_channel(body: ChannelBody, user: dict = Depends(require_staff)):
    if not video_notes.add_channel(body.channel_id, body.title.strip(), str(user["user_id"])):
        raise HTTPException(409, "Kênh này đã có trong danh sách tin cậy.")
    write_audit_log(user, "trust_channel", None, {"channel_id": body.channel_id, "title": body.title})
    return {"ok": True}


@router.delete("/channels/{channel_id}")
def remove_channel(channel_id: str, user: dict = Depends(require_staff)):
    if not video_notes.remove_channel(channel_id):
        raise HTTPException(404, "Không tìm thấy kênh.")
    write_audit_log(user, "untrust_channel", None, {"channel_id": channel_id})
    return {"ok": True}
