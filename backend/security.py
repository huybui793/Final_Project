"""Bảo mật tài khoản: kiểm tra đầu vào, băm mật khẩu, token đăng nhập (JWT)."""
import hashlib
import hmac
import re
from datetime import timedelta
from typing import Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from backend.config import settings
from backend.utils.time import now

ROLES = ("student", "teacher", "admin")
STAFF_ROLES = ("teacher", "admin")

_EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
_hasher = PasswordHasher()


# ------------------------------------------------------------ kiểm tra đầu vào
def normalize_email(email: str) -> str:
    return email.strip().lower()


def is_valid_email(email: str) -> bool:
    return _EMAIL_RE.match(email) is not None


def password_problems(password: str) -> list[str]:
    """Danh sách lý do mật khẩu chưa đủ mạnh (rỗng = hợp lệ)."""
    rules = [
        (len(password) >= 8, "Mật khẩu phải có ít nhất 8 ký tự"),
        (re.search(r"[A-Z]", password), "Mật khẩu phải có ít nhất 1 chữ hoa"),
        (re.search(r"[a-z]", password), "Mật khẩu phải có ít nhất 1 chữ thường"),
        (re.search(r"[0-9]", password), "Mật khẩu phải có ít nhất 1 chữ số"),
    ]
    return [message for ok, message in rules if not ok]


# ------------------------------------------------------------ mật khẩu
def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> tuple[bool, Optional[str]]:
    """Kiểm tra mật khẩu. Trả về (đúng/sai, hash mới nếu cần lưu lại).

    - Hash Argon2: kiểm tra bình thường; nếu tham số Argon2 đã cũ thì băm lại.
    - Hash SHA-256 (tài khoản tạo từ phiên bản đầu của dự án): nếu đúng thì
      trả về hash Argon2 mới để nâng cấp ngay khi người dùng đăng nhập.
    """
    if not stored_hash:
        return False, None

    if stored_hash.startswith("$argon2"):
        try:
            _hasher.verify(stored_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False, None
        return True, hash_password(password) if _hasher.check_needs_rehash(stored_hash) else None

    legacy = hashlib.sha256(password.encode("utf-8")).hexdigest()
    if hmac.compare_digest(stored_hash, legacy):
        return True, hash_password(password)
    return False, None


# ------------------------------------------------------------ token
def issue_token(user_id: str) -> str:
    issued = now()
    payload = {"sub": user_id, "iat": issued, "exp": issued + timedelta(days=settings.token_ttl_days)}
    return jwt.encode(payload, settings.session_secret, algorithm="HS256")


def read_token(token: str) -> Optional[str]:
    """user_id trong token, hoặc None nếu token sai chữ ký / hết hạn."""
    try:
        payload = jwt.decode(token, settings.session_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    sub = payload.get("sub")
    return str(sub) if sub else None
