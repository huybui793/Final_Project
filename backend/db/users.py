"""Tài khoản người dùng."""
import uuid
from typing import Any, Optional

from pymongo.errors import DuplicateKeyError

from backend.db.mongo import USERS, collection
from backend.security import hash_password, normalize_email, verify_password
from backend.utils.time import now_iso

# Không bao giờ đọc password_hash ra ngoài lớp này.
_PUBLIC = {"_id": 0, "password_hash": 0}


def _users():
    return collection(USERS)


def is_active(user: dict[str, Any]) -> bool:
    # Tài khoản cũ chưa có trường is_active được coi là đang hoạt động.
    return user.get("is_active", True) is not False


def role_of(user: dict[str, Any]) -> str:
    return str(user.get("role") or "student")


def create_user(email: str, password: str, name: str, role: str = "student") -> Optional[str]:
    """Tạo tài khoản, trả về user_id; None nếu email đã tồn tại.

    Unique index trên email bảo đảm hai request đăng ký cùng lúc không tạo trùng.
    """
    user_id = str(uuid.uuid4())
    try:
        _users().insert_one({
            "user_id": user_id,
            "email": normalize_email(email),
            "name": name.strip(),
            "password_hash": hash_password(password),
            "role": role,
            "is_active": True,
            "created_at": now_iso(),
        })
    except DuplicateKeyError:
        return None
    return user_id


def get_user(user_id: str) -> Optional[dict[str, Any]]:
    return _users().find_one({"user_id": user_id}, _PUBLIC)


def get_user_record(user_id: str) -> Optional[dict[str, Any]]:
    """Như get_user nhưng giữ _id (để suy ra ngày tạo của tài khoản cũ). Không trả ra API."""
    return _users().find_one({"user_id": user_id}, {"password_hash": 0})


def email_taken(email: str, except_user_id: Optional[str] = None) -> bool:
    found = _users().find_one({"email": normalize_email(email)}, {"user_id": 1})
    return bool(found) and found.get("user_id") != except_user_id


def check_login(email: str, password: str) -> Optional[dict[str, Any]]:
    """Người dùng nếu email + mật khẩu đúng và tài khoản không bị khóa, ngược lại None."""
    user = _users().find_one({"email": normalize_email(email)})
    if not user or not is_active(user):
        return None
    ok, upgraded_hash = verify_password(password, user.get("password_hash", ""))
    if not ok:
        return None
    if upgraded_hash:
        _users().update_one({"_id": user["_id"]}, {"$set": {"password_hash": upgraded_hash}})
    return get_user(user["user_id"])


def list_users() -> list[dict[str, Any]]:
    return list(_users().find({}, {"password_hash": 0}))


def list_students() -> list[dict[str, Any]]:
    return [u for u in list_users() if role_of(u) == "student"]


def names_by_id() -> dict[str, str]:
    return {str(u.get("user_id")): str(u.get("name") or "") for u in _users().find({}, {"user_id": 1, "name": 1})}


def update_user(user_id: str, changes: dict[str, Any]) -> None:
    _users().update_one({"user_id": user_id}, {"$set": changes})


def delete_user(user_id: str) -> bool:
    return _users().delete_one({"user_id": user_id}).deleted_count > 0
