"""Lỗi nghiệp vụ có thông báo dành cho người dùng.

Services ném AppError (không phụ thuộc FastAPI); main.py chuyển nó thành
response JSON {"detail": "..."} với mã HTTP tương ứng, giống HTTPException.
"""


class AppError(Exception):
    status_code = 400

    def __init__(self, message: str, status_code: int = 0):
        super().__init__(message)
        if status_code:
            self.status_code = status_code


class NotFound(AppError):
    status_code = 404


class Forbidden(AppError):
    status_code = 403


class Conflict(AppError):
    status_code = 409
