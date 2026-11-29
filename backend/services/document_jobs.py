"""Hàng đợi nạp tài liệu PDF vào kho tri thức, chạy nền.

Vì sao chạy nền? Nhúng (embedding) một tài liệu dài có thể mất vài phút, nhất là khi
chạm hạn mức API và phải chờ thử lại. Request tải lên trả về ngay mã tác vụ (job),
frontend hỏi lại trạng thái bằng GET /api/documents/{job_id} mỗi vài giây.

Trạng thái một tác vụ:  queued -> processing -> done | duplicate | error

Chỉ MỘT luồng xử lý: Chroma và hạn mức embedding không nên bị nhiều tài liệu dùng song song.
Danh sách tác vụ nằm trong bộ nhớ (mất khi khởi động lại server, nhưng tài liệu đã nạp
thì vẫn còn trong Chroma + MongoDB).
"""
import logging
import math
import os
import threading
import time
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from typing import Any, Optional

from backend.config import settings
from backend.db import documents
from backend.rag import relevance, store
from backend.rag.scope import tag_documents

log = logging.getLogger(__name__)

ACTIVE = ("queued", "processing")
KEEP_FINISHED_SECONDS = 3600
SECONDS_PER_BATCH = 10  # ước lượng thời gian nhúng một lô, để báo "còn khoảng N phút"


class RejectedDocument(ValueError):
    """Tài liệu không nạp được vì nội dung (thông báo an toàn để hiện cho người dùng)."""


@dataclass
class Job:
    user_id: str
    name: str
    status: str = "queued"
    pages: Optional[int] = None
    eta_seconds: Optional[int] = None
    error: Optional[str] = None
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    updated_at: float = field(default_factory=time.time)

    def public(self) -> dict[str, Any]:
        data = asdict(self)
        return {k: data[k] for k in ("id", "name", "status", "pages", "eta_seconds", "error")}


def check_document(pages: list) -> None:
    """Từ chối tài liệu không dùng được TRƯỚC khi tốn lượt embedding."""
    if not any((p.page_content or "").strip() for p in pages):
        raise RejectedDocument("PDF không có văn bản đọc được (có thể là bản scan).")
    if len(pages) > settings.max_pdf_pages:
        raise RejectedDocument(f"Tài liệu quá dài (tối đa {settings.max_pdf_pages} trang mỗi lần).")
    if not settings.doc_topic_check:
        return
    try:
        is_history = relevance.is_history_document(pages, raise_on_error=True)
    except Exception as exc:  # noqa: BLE001
        log.warning("Không kiểm tra được chủ đề tài liệu: %s", exc)
        raise RejectedDocument("Chưa kiểm tra được chủ đề tài liệu lúc này (có thể do hết hạn mức API "
                               "hoặc lỗi kết nối). Vui lòng thử lại sau ít phút.") from exc
    if not is_history:
        raise RejectedDocument("Tài liệu này không thuộc chủ đề lịch sử nên không được nạp. "
                               "Hãy tải giáo trình, bài giảng hoặc tư liệu lịch sử.")


class DocumentJobs:
    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="doc-index")
        self._futures: list[Future] = []

    # ---------------------------------------------------- tra cứu
    def active_count(self, user_id: str) -> int:
        with self._lock:
            return sum(1 for j in self._jobs.values() if j.user_id == user_id and j.status in ACTIVE)

    def get(self, job_id: str, user_id: str) -> Optional[dict[str, Any]]:
        """Chỉ chủ của tác vụ mới xem được."""
        with self._lock:
            job = self._jobs.get(job_id)
            return job.public() if job and job.user_id == user_id else None

    # ---------------------------------------------------- tạo tác vụ
    def add(self, job: Job) -> Job:
        self._prune()
        with self._lock:
            self._jobs[job.id] = job
        return job

    def submit(self, user_id: str, name: str, temp_path: str, file_hash: str, owner_id: Optional[str]) -> Job:
        """Đưa file (đã lưu tạm) vào hàng đợi. owner_id=None: kho chung."""
        job = self.add(Job(user_id=user_id, name=name))
        self._futures.append(self._executor.submit(self._run, job.id, temp_path, file_hash, name, owner_id))
        return job

    def wait_all(self) -> None:
        """Chờ mọi tác vụ chạy xong (dùng trong test)."""
        for future in list(self._futures):
            future.result()
        self._futures.clear()

    # ---------------------------------------------------- xử lý (luồng nền)
    def _update(self, job_id: str, **changes: Any) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                for key, value in changes.items():
                    setattr(job, key, value)
                job.updated_at = time.time()

    def _run(self, job_id: str, temp_path: str, file_hash: str, name: str, owner_id: Optional[str]) -> None:
        try:
            self._update(job_id, status="processing")
            # Trong lúc chờ tới lượt, có thể một tác vụ khác vừa nạp đúng file này.
            if documents.is_available_to(file_hash, owner_id):
                self._update(job_id, status="duplicate")
                return

            pages = store.load_pdf_pages(temp_path, display_name=name)
            check_document(pages)
            batches = math.ceil(len(pages) / store.BATCH_PAGES)
            self._update(job_id, pages=len(pages), eta_seconds=batches * SECONDS_PER_BATCH)

            tag_documents(pages, owner_id=owner_id, file_hash=file_hash)
            store.get_knowledge_base().add_documents(pages)
            documents.mark_indexed(file_hash, name, owner_id, pages=len(pages), uploaded_by=self._uploader(job_id))
            self._update(job_id, status="done", eta_seconds=0)
        except RejectedDocument as exc:
            self._update(job_id, status="error", error=str(exc))
        except Exception:  # noqa: BLE001
            log.exception("Không nạp được tài liệu %s", name)
            self._cleanup(owner_id, file_hash)
            self._update(job_id, status="error", error="Không xử lý được tài liệu. Vui lòng thử lại sau.")
        finally:
            try:
                os.remove(temp_path)
            except OSError:
                pass

    @staticmethod
    def _cleanup(owner_id: Optional[str], file_hash: str) -> None:
        """Xóa các lô đã nạp dở của file bị lỗi, để tải lại không bị trùng đoạn."""
        try:
            if not documents.is_indexed(file_hash, owner_id):
                store.get_knowledge_base().delete_file(owner_id, file_hash)
        except Exception:  # noqa: BLE001
            log.exception("Không dọn được phần nạp dở của %s", file_hash)

    def _uploader(self, job_id: str) -> Optional[str]:
        with self._lock:
            job = self._jobs.get(job_id)
            return job.user_id if job else None

    def _prune(self) -> None:
        """Quên các tác vụ đã xong quá một giờ."""
        cutoff = time.time() - KEEP_FINISHED_SECONDS
        with self._lock:
            for job_id in [i for i, j in self._jobs.items() if j.status not in ACTIVE and j.updated_at < cutoff]:
                del self._jobs[job_id]


jobs = DocumentJobs()
