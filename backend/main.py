"""Điểm khởi động backend.

Chạy (từ thư mục gốc dự án, nơi có file .env):
    uvicorn backend.main:app --host 127.0.0.1 --port 8000
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend.config import settings
from backend.db import documents
from backend.db.mongo import ensure_indexes
from backend.errors import AppError
from backend.routers import admin, admin_students, auth, chat, events, knowledge, manage, quizzes, teacher, videos
from backend.routers import documents as documents_router

log = logging.getLogger(__name__)

ROUTERS = [
    auth.router, chat.router, documents_router.router, quizzes.router,
    teacher.router, manage.router, knowledge.router, videos.router,
    admin.router, admin_students.router, events.router,
]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_indexes()
    # Một lần duy nhất: chuyển danh sách tài liệu từ file JSON cũ sang MongoDB.
    documents.import_legacy_manifest(settings.chroma_dir / "indexed_files.json")
    yield


def create_app(run_startup: bool = True) -> FastAPI:
    settings.require_session_secret()
    # API chỉ được máy chủ Next.js gọi, nên tắt trang tài liệu tự động (/docs).
    app = FastAPI(title="Sử Việt API", docs_url=None, redoc_url=None, openapi_url=None,
                  lifespan=lifespan if run_startup else None)

    @app.exception_handler(AppError)
    async def app_error(_request: Request, exc: AppError):
        return JSONResponse({"detail": str(exc)}, status_code=exc.status_code)

    @app.middleware("http")
    async def utf8_json(request: Request, call_next):
        """Ghi rõ charset=utf-8 cho mọi response JSON (kể cả lỗi 401/422 mặc định của FastAPI).
        Trình duyệt tự hiểu UTF-8, nhưng PowerShell 5 thì cần, nếu không tiếng Việt bị lỗi font."""
        response = await call_next(request)
        if response.headers.get("content-type") == "application/json":
            response.headers["content-type"] = "application/json; charset=utf-8"
        return response

    for router in ROUTERS:
        app.include_router(router)
    return app


logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
app = create_app()
