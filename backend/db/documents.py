"""Danh sách tài liệu PDF đã nạp vào kho vector (thay cho file indexed_files.json cũ).

    {file_hash, owner_id: None (kho chung) | "<user_id>" (kho riêng), name, pages, indexed_at}

Lưu trong MongoDB thay vì file JSON vì nhiều luồng (luồng nạp nền và request xóa)
có thể cùng ghi: với file JSON, lần ghi sau đè mất lần ghi trước.
Mỗi file chỉ được nạp một lần cho mỗi kho: unique index (owner_id, file_hash).
"""
import json
import logging
from pathlib import Path
from typing import Any, Optional

from pymongo.errors import DuplicateKeyError

from backend.db.mongo import DOCUMENTS, collection
from backend.utils.time import now_iso

log = logging.getLogger(__name__)


def _docs():
    return collection(DOCUMENTS)


def is_indexed(file_hash: str, owner_id: Optional[str] = None) -> bool:
    return _docs().count_documents({"file_hash": file_hash, "owner_id": owner_id}, limit=1) > 0


def is_available_to(file_hash: str, owner_id: Optional[str]) -> bool:
    """File đã dùng được với người này chưa: có trong kho chung, hoặc trong kho riêng của họ."""
    return is_indexed(file_hash, None) or (owner_id is not None and is_indexed(file_hash, owner_id))


def mark_indexed(file_hash: str, name: str, owner_id: Optional[str] = None,
                 pages: Optional[int] = None, indexed_at: Optional[str] = None,
                 uploaded_by: Optional[str] = None) -> None:
    try:
        _docs().insert_one({
            "file_hash": file_hash, "owner_id": owner_id, "name": name,
            "pages": pages, "indexed_at": indexed_at or now_iso(), "uploaded_by": uploaded_by,
        })
    except DuplicateKeyError:
        pass


def list_private(owner_id: str) -> list[dict[str, Any]]:
    """Tài liệu riêng của một người, mới nhất trước (định dạng frontend đang dùng)."""
    rows = _docs().find({"owner_id": owner_id}, {"_id": 0}).sort("indexed_at", -1)
    return [{"id": r["file_hash"], "name": r.get("name"), "indexed_at": r.get("indexed_at")} for r in rows]


def list_shared() -> list[dict[str, Any]]:
    """Tài liệu trong KHO CHUNG (giáo viên/admin tải lên), mới nhất trước."""
    return list(_docs().find({"owner_id": None}, {"_id": 0}).sort("indexed_at", -1))


def count_private(owner_id: str) -> int:
    return _docs().count_documents({"owner_id": owner_id})


def find(owner_id: Optional[str], file_hash: Optional[str] = None) -> list[dict[str, Any]]:
    query: dict[str, Any] = {"owner_id": owner_id}
    if file_hash:
        query["file_hash"] = file_hash
    return list(_docs().find(query, {"_id": 0}))


def list_all() -> list[dict[str, Any]]:
    return list(_docs().find({}, {"_id": 0}).sort("indexed_at", -1))


def remove(owner_id: Optional[str], file_hash: str) -> None:
    _docs().delete_one({"owner_id": owner_id, "file_hash": file_hash})


def import_legacy_manifest(path: Path) -> int:
    """Chuyển các mục trong indexed_files.json (phiên bản cũ) sang MongoDB. Chạy lại an toàn."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return 0
    moved = 0
    for key, entry in (data or {}).items():
        if not isinstance(entry, dict):
            continue
        file_hash = entry.get("file_hash") or key.split(":")[-1]
        owner = entry.get("owner_id")
        if not is_indexed(file_hash, owner):
            mark_indexed(file_hash, str(entry.get("name") or file_hash), owner, indexed_at=entry.get("indexed_at"))
            moved += 1
    if moved:
        log.info("Đã chuyển %d tài liệu từ %s sang MongoDB", moved, path.name)
    return moved
