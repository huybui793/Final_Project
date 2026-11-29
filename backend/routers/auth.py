"""Đăng ký, đăng nhập, thông tin người dùng hiện tại."""
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.db import users
from backend.deps import current_user
from backend.security import is_valid_email, issue_token, normalize_email, password_problems
from backend.services import rate_limit

router = APIRouter(prefix="/api")


class LoginBody(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class RegisterBody(LoginBody):
    name: str = Field(min_length=1, max_length=100)


def profile(user: dict[str, Any]) -> dict[str, str]:
    return {"id": str(user["user_id"]), "name": str(user.get("name") or ""), "role": users.role_of(user)}


def session(user: dict[str, Any]) -> dict[str, Any]:
    return {"token": issue_token(str(user["user_id"])), "user": profile(user)}


@router.post("/auth/login")
def login(body: LoginBody):
    # Giới hạn theo email, không theo IP: mọi request đều đi qua máy chủ Next.js nên có chung một IP.
    rate_limit.check("login:" + normalize_email(body.email), 8, 300, "đăng nhập")
    user = users.check_login(body.email, body.password)
    if not user:
        raise HTTPException(401, "Email hoặc mật khẩu không đúng.")
    return session(user)


@router.post("/auth/register")
def register(body: RegisterBody):
    email = normalize_email(body.email)
    rate_limit.check("register:" + email, 5, 3600, "đăng ký")
    if not body.name.strip():
        raise HTTPException(422, "Vui lòng nhập họ và tên.")
    if not is_valid_email(email):
        raise HTTPException(422, "Email không đúng định dạng.")
    problems = password_problems(body.password)
    if problems:
        raise HTTPException(422, "; ".join(problems))
    # Tự đăng ký luôn là học sinh; tài khoản giáo viên do admin tạo.
    user_id = users.create_user(email, body.password, body.name, role="student")
    if not user_id:
        raise HTTPException(409, "Email này đã được đăng ký.")
    return session(users.get_user(user_id))


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return profile(user)
