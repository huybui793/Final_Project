"""Cấu hình ứng dụng: mọi biến môi trường được đọc tại đây.

Các module khác chỉ dùng `settings.<tên>` nên khi cần biết hệ thống
có những tham số nào, chỉ cần đọc file này.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def _env_int(name: str, default: int) -> int:
    try:
        return int(_env(name, str(default)))
    except ValueError:
        return default


@dataclass
class Settings:
    # --- Kết nối và bí mật ---
    mongo_uri: str = field(default_factory=lambda: _env("MONGO_URI"))
    mongo_db: str = field(default_factory=lambda: _env("MONGO_DB", "history_ai_assistant"))
    session_secret: str = field(default_factory=lambda: _env("SESSION_SECRET"))
    gemini_api_key: str = field(default_factory=lambda: _env("GEMINI_API_KEY"))
    youtube_api_key: str = field(default_factory=lambda: _env("YOUTUBE_API_KEY"))

    # --- Đăng nhập ---
    token_ttl_days: int = 30

    # --- Kho tài liệu (Chroma + docstore của đoạn cha) ---
    chroma_dir: Path = PROJECT_ROOT / "chroma_db"
    parent_store_dir: Path = PROJECT_ROOT / "parent_docs_store"

    # --- Giới hạn tải tài liệu ---
    max_pdf_bytes: int = 20 * 1024 * 1024
    max_pdf_pages: int = 100
    max_active_uploads_per_user: int = 3
    max_private_docs_per_student: int = field(
        default_factory=lambda: _env_int("MAX_PRIVATE_DOCS_PER_STUDENT", 10)
    )

    # --- Bật/tắt các bước kiểm tra chủ đề ---
    # DOC_TOPIC_CHECK=off  : không chặn tài liệu không phải lịch sử
    doc_topic_check: bool = field(default_factory=lambda: _env("DOC_TOPIC_CHECK", "on").lower() != "off")
    # RAG_TOPIC_CHECK=gray|always|off (xem backend/rag/relevance.py)
    rag_topic_check: str = field(default_factory=lambda: _env("RAG_TOPIC_CHECK", "gray").lower())

    # --- Trò chuyện nhiều lượt ---
    chat_history_turns: int = 4  # số cặp hỏi-đáp gần nhất đưa vào ngữ cảnh

    # --- Bài kiểm tra ---
    submit_grace_seconds: int = 20  # chênh lệch cho phép do độ trễ mạng khi nộp bài

    # --- Hạn mức embedding (gói miễn phí của Gemini: 100 đoạn / phút) ---
    embed_per_minute: int = field(default_factory=lambda: _env_int("EMBED_PER_MINUTE", 90))

    rate_limit_disabled: bool = field(default_factory=lambda: _env("RATE_LIMIT_DISABLED") == "1")

    def require_session_secret(self) -> None:
        if len(self.session_secret) < 32:
            raise RuntimeError(
                "Chưa cấu hình SESSION_SECRET (>= 32 ký tự) trong file .env. Tạo nhanh bằng: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )


settings = Settings()
