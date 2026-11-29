"""Phạm vi tài liệu: ai được truy xuất đoạn nào. Có 3 mức tin cậy:

    scope (metadata)   nguồn                                           ai thấy
    ----------------   ---------------------------------------------   ---------------------------
    (không có)         tài liệu giáo viên/admin tải lên, tài liệu cũ   mọi người        ĐÃ KIỂM DUYỆT
    "video"            ghi chú video đã duyệt / từ kênh tin cậy         mọi người        ĐÃ KIỂM DUYỆT
    "video_pending"    ghi chú video học sinh vừa thêm, chờ duyệt       người đã yêu cầu CHƯA KIỂM DUYỆT
    "private"          PDF học sinh tự tải lên                          chủ sở hữu       tài liệu riêng

ParentDocumentRetriever chép metadata của đoạn cha sang đoạn con, nên bộ lọc
áp dụng được ngay ở bước tìm kiếm vector trong Chroma.
"""
from typing import Any, Iterable, Optional

PRIVATE_SCOPE = "private"
VIDEO_SCOPE = "video"
VIDEO_PENDING_SCOPE = "video_pending"
_NOT_SHARED = [PRIVATE_SCOPE, VIDEO_PENDING_SCOPE]


def visible_filter(owner_id: Optional[str], video_ids: Iterable[str] = ()) -> Optional[dict[str, Any]]:
    """Bộ lọc Chroma cho một người dùng:
    tài liệu chung + tài liệu riêng của họ + ghi chú video chưa duyệt mà chính họ đã yêu cầu.

    owner_id=None: không lọc (công cụ đánh giá eval/ chạy trên kho chung).
    `$nin` khớp cả tài liệu không có trường `scope`, nên tài liệu cũ vẫn thấy được.
    """
    if owner_id is None:
        return None
    clauses: list[dict[str, Any]] = [{"owner_id": str(owner_id)}, {"scope": {"$nin": _NOT_SHARED}}]
    video_ids = sorted(set(video_ids))
    if video_ids:
        clauses.append({"video_id": {"$in": video_ids}})
    return {"$or": clauses}


def is_unverified(metadata: dict[str, Any]) -> bool:
    return (metadata or {}).get("scope") == VIDEO_PENDING_SCOPE


def file_filter(owner_id: Optional[str], file_hash: str) -> dict[str, Any]:
    """Bộ lọc các đoạn của MỘT file PDF trong MỘT kho (dùng khi xóa)."""
    if owner_id is None:
        return {"$and": [{"file_hash": file_hash}, {"scope": {"$nin": _NOT_SHARED}}]}
    return {"$and": [{"owner_id": str(owner_id)}, {"file_hash": file_hash}]}


def tag_documents(documents: list, owner_id: Optional[str] = None, file_hash: Optional[str] = None) -> list:
    """Gắn mã file và chủ sở hữu vào metadata trước khi nạp PDF."""
    for doc in documents:
        if file_hash:
            doc.metadata["file_hash"] = file_hash
        if owner_id is not None:
            doc.metadata["owner_id"] = str(owner_id)
            doc.metadata["scope"] = PRIVATE_SCOPE
    return documents
