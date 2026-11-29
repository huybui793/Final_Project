"""Dependency dùng chung cho các route.

    user: dict = Depends(current_user)                    # bắt buộc đăng nhập
    user: dict = Depends(require_roles("teacher", "admin"))  # bắt buộc đúng vai trò

Quyền và trạng thái khóa luôn được đọc lại từ MongoDB ở MỖI request, nên khi admin
khóa tài khoản hoặc đổi vai trò thì có hiệu lực ngay, không phải chờ token hết hạn.
"""
from typing import Any, Callable, Optional

from fastapi import Depends, Header, HTTPException

from backend.db import users
from backend.security import read_token


def current_user(authorization: Optional[str] = Header(None)) -> dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Chưa đăng nhập.")
    user_id = read_token(authorization[7:].strip())
    if user_id is None:
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
    user = users.get_user(user_id)
    if not user or not users.is_active(user):
        raise HTTPException(401, "Tài khoản không khả dụng.")
    return user


def require_roles(*roles: str) -> Callable[..., dict[str, Any]]:
    def check(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
        if users.role_of(user) not in roles:
            raise HTTPException(403, "Không có quyền truy cập.")
        return user

    return check


require_staff = require_roles("teacher", "admin")
require_admin = require_roles("admin")
