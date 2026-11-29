"""Tải tài liệu PDF vào kho tri thức của trợ lý AI.

- Giáo viên / admin: tài liệu vào KHO CHUNG, mọi người dùng được.
- Học sinh: tài liệu vào KHO RIÊNG, chỉ chính họ truy xuất được, có hạn mức số tài liệu.

Luồng: lưu file tạm (kiểm tra dung lượng + chữ ký "%PDF-") -> băm SHA-256 để không nạp trùng
-> đưa vào hàng đợi chạy nền (services/document_jobs.py) -> frontend hỏi trạng thái theo job id.
"""
import os
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from backend.config import settings
from backend.db import documents
from backend.db.users import role_of
from backend.deps import current_user
from backend.rag.store import file_sha256, get_knowledge_base
from backend.security import STAFF_ROLES
from backend.services import rate_limit
from backend.services.document_jobs import Job, jobs

router = APIRouter(prefix="/api/documents")

CHUNK = 1024 * 1024


def _save_upload(file: UploadFile) -> str:
    """Ghi file tải lên ra file tạm, kiểm tra dung lượng và chữ ký PDF. Trả về đường dẫn."""
    fd, path = tempfile.mkstemp(prefix="suviet_upload_", suffix=".pdf")
    try:
        size, head = 0, b""
        with os.fdopen(fd, "wb") as out:
            while chunk := file.file.read(CHUNK):
                head = head or chunk[:5]
                size += len(chunk)
                if size > settings.max_pdf_bytes:
                    raise HTTPException(413, f"Tệp vượt quá {settings.max_pdf_bytes // CHUNK} MB.")
                out.write(chunk)
        if head != b"%PDF-":
            raise HTTPException(422, "Tệp không phải PDF hợp lệ.")
        return path
    except BaseException:
        _remove(path)
        raise


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


@router.post("", status_code=202)
def upload(file: UploadFile = File(...), user: dict = Depends(current_user)):
    user_id = str(user["user_id"])
    rate_limit.check("upload:" + user_id, 10, 600, "tải tài liệu")
    name = Path(file.filename or "").name[:150]  # chỉ giữ tên file, bỏ đường dẫn
    if not name.lower().endswith(".pdf"):
        raise HTTPException(415, "Chỉ hỗ trợ tệp PDF.")

    owner_id: Optional[str] = None if role_of(user) in STAFF_ROLES else user_id
    active = jobs.active_count(user_id)
    if active >= settings.max_active_uploads_per_user:
        raise HTTPException(429, "Bạn đang có nhiều tài liệu được xử lý. Vui lòng chờ xong rồi tải tiếp.")
    limit = settings.max_private_docs_per_student
    if owner_id is not None and documents.count_private(owner_id) + active >= limit:
        raise HTTPException(429, f"Bạn đã đạt giới hạn {limit} tài liệu riêng. Hãy xóa bớt tài liệu cũ rồi tải tiếp.")

    path = _save_upload(file)
    file_hash = file_sha256(path)
    if documents.is_available_to(file_hash, owner_id):
        _remove(path)
        return jobs.add(Job(user_id=user_id, name=name, status="duplicate")).public()
    return jobs.submit(user_id, name, path, file_hash, owner_id).public()


@router.get("")
def list_mine(user: dict = Depends(current_user)):
    """Tài liệu riêng của người dùng hiện tại (tài liệu chung không liệt kê ở đây)."""
    return documents.list_private(str(user["user_id"]))


@router.get("/{job_id}")
def job_status(job_id: str, user: dict = Depends(current_user)):
    data = jobs.get(job_id, str(user["user_id"]))
    if data is None:
        raise HTTPException(404, "Không tìm thấy tác vụ.")
    return data


@router.delete("/{file_id}")
def delete_mine(file_id: str, user: dict = Depends(current_user)):
    """Xóa một tài liệu riêng của chính mình. Không xóa được tài liệu chung hay của người khác."""
    user_id = str(user["user_id"])
    if not documents.find(user_id, file_id):
        raise HTTPException(404, "Không tìm thấy tài liệu của bạn.")
    get_knowledge_base().delete_file(user_id, file_id)
    documents.remove(user_id, file_id)
    return {"ok": True}


def delete_all_private(user_id: str) -> None:
    """Dọn toàn bộ tài liệu riêng khi tài khoản bị xóa."""
    entries = documents.find(user_id)
    if not entries:
        return
    kb = get_knowledge_base()
    for entry in entries:
        kb.delete_file(user_id, entry["file_hash"])
        documents.remove(user_id, entry["file_hash"])
