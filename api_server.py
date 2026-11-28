"""REST API cho frontend Next.js (Sử Việt).

Lớp mỏng này chỉ gọi lại code sẵn có của dự án (database.database,
core.rag_pipeline, core.pdf_process, auth); không thay thế logic nào.

Chạy (từ thư mục FinalProject, cùng nơi có .env):
    uvicorn api_server:app --host 127.0.0.1 --port 8000

Biến môi trường (.env):
    MONGO_URI, GEMINI_API_KEY   - đã có sẵn
    SESSION_SECRET              - MỚI, chuỗi ngẫu nhiên >= 32 ký tự để ký token đăng nhập
"""
from __future__ import annotations

import logging
import math
import os
import re
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import jwt
from dotenv import load_dotenv
from pymongo.errors import DuplicateKeyError
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

from auth import is_valid_email, validate_password  # noqa: E402
from core.pdf_process import (  # noqa: E402
    add_documents_to_retriever,
    create_retriever,
    create_vector_store,
    delete_private_documents,
    file_sha256,
    is_file_indexed,
    list_private_documents,
    load_and_split_pdf,
    mark_file_indexed,
    tag_documents,
)
from core.exam_grading import (  # noqa: E402
    answers_are_valid,
    exam_to_quiz,
    grade,
    parse_exam,
)
from core import rate_limit  # noqa: E402
from core.rag_pipeline import answer_question, is_history_document  # noqa: E402
from database.database import (  # noqa: E402
    db,
    get_all_exams,
    get_exam_attempt,
    get_exam_by_id,
    get_user_by_id,
    now_iso,
    register_user,
    save_quiz_result,
    start_exam_attempt,
    submit_exam,
    verify_login,
)

SESSION_SECRET = os.getenv("SESSION_SECRET", "")
if len(SESSION_SECRET) < 32:
    raise RuntimeError(
        "Chưa cấu hình SESSION_SECRET (>= 32 ký tự) trong file .env. "
        "Tạo nhanh bằng: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
    )
TOKEN_TTL = timedelta(days=30)

# Kết quả luyện tập của giao diện web. Dùng collection riêng để không lẫn với
# quiz_results (dùng cho thống kê chủ đề yếu: topic / is_correct).
learning_results_col = db["learning_results"]

try:
    # Mỗi học sinh chỉ có một bài nộp cho mỗi bài kiểm tra. Index này làm cho
    # việc nộp bài là nguyên tử (hai request đồng thời không thể cùng thành công).
    # Bài luyện tập (exam_id = None) không bị ràng buộc.
    learning_results_col.create_index(
        [("user_id", 1), ("exam_id", 1)],
        unique=True,
        partialFilterExpression={"exam_id": {"$type": "string"}},
        name="uniq_user_exam",
    )
except Exception as _exc:  # dữ liệu cũ đang có bản ghi trùng -> xoá bản trùng rồi khởi động lại
    print(f"[DB] Không tạo được index uniq_user_exam: {_exc}")

app = FastAPI(title="Sử Việt API", docs_url=None, redoc_url=None, openapi_url=None)


# ----------------------------------------------------------------------------
# Auth
# ----------------------------------------------------------------------------
def _issue_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": user_id, "iat": now, "exp": now + TOKEN_TTL},
        SESSION_SECRET,
        algorithm="HS256",
    )


def _profile(user: dict[str, Any]) -> dict[str, str]:
    return {
        "id": str(user["user_id"]),
        "name": str(user.get("name") or ""),
        "role": str(user.get("role") or "student"),
    }


def current_user(authorization: Optional[str] = Header(None)) -> dict[str, Any]:
    """Xác thực mỗi request; quyền và trạng thái khoá luôn đọc lại từ MongoDB."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Chưa đăng nhập.")
    try:
        payload = jwt.decode(
            authorization[7:].strip(), SESSION_SECRET, algorithms=["HS256"]
        )
    except jwt.PyJWTError:
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
    user = get_user_by_id(payload.get("sub"))
    if not user or user.get("is_active", True) is False:
        raise HTTPException(401, "Tài khoản không khả dụng.")
    return user


class LoginBody(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)


class RegisterBody(LoginBody):
    name: str = Field(min_length=1, max_length=100)


@app.post("/api/auth/login")
def login(body: LoginBody):
    # Giới hạn theo email. Không giới hạn theo IP vì frontend gọi API từ máy chủ Next.js:
    # mọi người dùng sẽ có chung một IP và bị chặn lẫn nhau.
    rate_limit.check("login:" + body.email.strip().lower(), 8, 300, "đăng nhập")
    user_id, _name, _role = verify_login(body.email, body.password)
    if not user_id:
        raise HTTPException(401, "Email hoặc mật khẩu không đúng.")
    user = get_user_by_id(user_id)
    return {"token": _issue_token(user_id), "user": _profile(user)}


@app.post("/api/auth/register")
def register(body: RegisterBody):
    rate_limit.check("register:" + body.email.strip().lower(), 5, 3600, "đăng ký")
    if not body.name.strip():
        raise HTTPException(422, "Vui lòng nhập họ và tên.")
    if not is_valid_email(body.email.strip()):
        raise HTTPException(422, "Email không đúng định dạng.")
    ok, errors = validate_password(body.password)
    if not ok:
        raise HTTPException(422, "; ".join(errors))
    user_id = str(uuid.uuid4())
    if not register_user(user_id, body.email, body.password, body.name):
        raise HTTPException(409, "Email này đã được đăng ký.")
    user = get_user_by_id(user_id)
    return {"token": _issue_token(user_id), "user": _profile(user)}


@app.get("/api/me")
def me(user: dict = Depends(current_user)):
    return _profile(user)


from core.teacher_exams import build_router as build_teacher_exams_router  # noqa: E402

app.include_router(build_teacher_exams_router(current_user))

from core.admin_api import build_router as build_admin_router  # noqa: E402

app.include_router(build_admin_router(current_user, on_user_deleted=lambda uid: purge_user_documents(uid)))

from core.admin_students import build_router as build_admin_students_router  # noqa: E402

app.include_router(build_admin_students_router(current_user))

from core.realtime import build_router as build_realtime_router, hub  # noqa: E402

app.include_router(build_realtime_router(current_user))

from core.exam_manage import build_router as build_exam_manage_router  # noqa: E402

app.include_router(build_exam_manage_router(current_user))


# ----------------------------------------------------------------------------
# Chat (RAG)
# ----------------------------------------------------------------------------
_rag_lock = threading.Lock()
_rag: Optional[tuple[Any, Any]] = None


def _rag_resources() -> tuple[Any, Any]:
    """Khởi tạo retriever/vector store một lần cho cả tiến trình."""
    global _rag
    with _rag_lock:
        if _rag is None:
            vector_store = create_vector_store(str(PROJECT_ROOT / "chroma_db"))
            retriever = create_retriever(
                vector_store, str(PROJECT_ROOT / "parent_docs_store")
            )
            _rag = (retriever, vector_store)
        return _rag


class ChatBody(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@app.post("/api/chat")
def chat(body: ChatBody, user: dict = Depends(current_user)):
    rate_limit.check("chat:" + str(user["user_id"]), 20, 60, "gửi câu hỏi")
    retriever, vector_store = _rag_resources()
    # Mỗi người chỉ truy xuất tài liệu chung + tài liệu riêng của chính mình.
    result = answer_question(
        retriever, vector_store, body.message.strip(), owner_id=str(user["user_id"])
    )

    if not isinstance(result, dict):
        return {"answer": str(result), "sources": [], "videos": []}

    if result.get("type") == "rag_answer":
        source = result.get("source")
        return {
            "answer": str(result.get("answer") or "Chưa có nội dung trả lời."),
            "sources": [str(source)] if source else [],
            "videos": [],
        }

    videos = []
    for v in result.get("videos") or []:
        if isinstance(v, dict) and str(v.get("url", "")).startswith(("https://", "http://")):
            videos.append({"title": str(v.get("title") or "Video tham khảo"), "url": str(v["url"])})
    return {
        "answer": str(result.get("message") or "Chưa tìm thấy câu trả lời phù hợp."),
        "sources": [],
        "videos": videos,
    }


# ----------------------------------------------------------------------------
# Tài liệu PDF: thêm vào kho tri thức của trợ lý AI
# ----------------------------------------------------------------------------
# Luồng nạp tài liệu: băm SHA-256 để không nạp trùng,
# load_and_split_pdf -> add_documents_to_retriever -> mark_file_indexed.
# Việc nạp chạy nền vì tài liệu dài có thể phải chờ khi chạm quota embedding (retry có backoff)
# (tránh vượt quota embedding của Gemini), nên tài liệu dài có thể mất vài phút.
# Frontend gửi file rồi hỏi lại trạng thái bằng GET /api/documents/{id}.
log = logging.getLogger("uvicorn.error")

MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_PDF_PAGES = 100
MAX_ACTIVE_DOCS_PER_USER = 3
MAX_PRIVATE_DOCS_PER_STUDENT = int(os.getenv("MAX_PRIVATE_DOCS_PER_STUDENT", "10"))
JOB_TTL_SECONDS = 3600
BATCH_PAGES = 10  # khớp batch_size của add_documents_to_retriever
SECONDS_PER_BATCH = 10  # ước lượng thời gian nhúng một lô (chưa gồm thời gian chờ nếu chạm quota)
CHROMA_DIR = str(PROJECT_ROOT / "chroma_db")  # cùng nơi lưu manifest với app.py

_ACTIVE_STATUSES = ("queued", "processing")
_doc_jobs: dict[str, dict[str, Any]] = {}
_doc_jobs_lock = threading.Lock()
# Một worker duy nhất: Chroma và quota embedding không nên bị nhiều tài liệu chạy song song.
_doc_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="doc-index")


def _public_job(job: dict[str, Any]) -> dict[str, Any]:
    return {k: job[k] for k in ("id", "name", "status", "pages", "eta_seconds", "error")}


def _update_job(job_id: str, **changes: Any) -> None:
    with _doc_jobs_lock:
        job = _doc_jobs.get(job_id)
        if job:
            job.update(changes, updated_at=time.time())


def _prune_jobs() -> None:
    cutoff = time.time() - JOB_TTL_SECONDS
    with _doc_jobs_lock:
        for jid in [
            jid for jid, j in _doc_jobs.items()
            if j["status"] not in _ACTIVE_STATUSES and j["updated_at"] < cutoff
        ]:
            del _doc_jobs[jid]


def _remove_file(path: Optional[str]) -> None:
    if path:
        try:
            os.remove(path)
        except OSError:
            pass


def _already_available(file_hash: str, owner_id: Optional[str]) -> bool:
    """File đã dùng được với người này chưa: có trong kho chung, hoặc đã nạp riêng cho họ."""
    if is_file_indexed(file_hash, CHROMA_DIR):
        return True
    return owner_id is not None and is_file_indexed(file_hash, CHROMA_DIR, owner_id=owner_id)


def _check_document_topic(documents) -> None:
    """Từ chối tài liệu không thuộc chủ đề lịch sử TRƯỚC khi tốn lượt nhúng (embedding).

    Tắt bằng DOC_TOPIC_CHECK=off. LLM lỗi -> báo lỗi tạm thời, không kết luận sai chủ đề."""
    if os.getenv("DOC_TOPIC_CHECK", "on").strip().lower() == "off":
        return
    try:
        ok = is_history_document(documents, raise_on_error=True)
    except Exception:
        log.exception("Không kiểm tra được chủ đề tài liệu")
        raise ValueError(
            "Chưa kiểm tra được chủ đề tài liệu lúc này (có thể do hết hạn mức API hoặc lỗi kết nối). "
            "Vui lòng thử lại sau ít phút."
        )
    if not ok:
        raise ValueError(
            "Tài liệu này không thuộc chủ đề lịch sử nên không được nạp. "
            "Hãy tải giáo trình, bài giảng hoặc tư liệu lịch sử."
        )


def _index_document(job_id: str, temp_path: str, file_hash: str, name: str, owner_id: Optional[str] = None) -> None:
    """Chạy trong worker nền. owner_id=None: tài liệu chung (giáo viên); ngược lại: tài liệu riêng."""
    try:
        _update_job(job_id, status="processing")
        # Có thể một job khác vừa nạp cùng file này trong lúc chờ tới lượt.
        if _already_available(file_hash, owner_id):
            _update_job(job_id, status="duplicate")
            return

        documents = load_and_split_pdf(temp_path, display_name=name)
        if not any((d.page_content or "").strip() for d in documents):
            raise ValueError("PDF không có văn bản đọc được (có thể là bản scan).")
        if len(documents) > MAX_PDF_PAGES:
            raise ValueError(f"Tài liệu quá dài (tối đa {MAX_PDF_PAGES} trang mỗi lần).")
        _check_document_topic(documents)
        _update_job(
            job_id,
            pages=len(documents),
            eta_seconds=math.ceil(len(documents) / BATCH_PAGES) * SECONDS_PER_BATCH,
        )

        tag_documents(documents, owner_id=owner_id, file_hash=file_hash)
        retriever, _ = _rag_resources()
        add_documents_to_retriever(retriever, documents)
        mark_file_indexed(file_hash, name, CHROMA_DIR, owner_id=owner_id)
        _update_job(job_id, status="done", eta_seconds=0)
    except ValueError as exc:  # lỗi do nội dung tài liệu, an toàn để báo lại
        _update_job(job_id, status="error", error=str(exc))
    except Exception:
        log.exception("Không nạp được tài liệu %s", name)
        _update_job(job_id, status="error", error="Không xử lý được tài liệu. Vui lòng thử lại sau.")
    finally:
        _remove_file(temp_path)


@app.post("/api/documents", status_code=202)
def upload_document(file: UploadFile = File(...), user: dict = Depends(current_user)):
    rate_limit.check("upload:" + str(user["user_id"]), 10, 600, "tải tài liệu")
    name = Path(file.filename or "").name[:150]  # chỉ giữ tên file, bỏ đường dẫn
    if not name.lower().endswith(".pdf"):
        raise HTTPException(415, "Chỉ hỗ trợ tệp PDF.")

    user_id = str(user["user_id"])
    # Giáo viên/quản trị tải vào kho chung (mọi người dùng được). Người dùng khác chỉ
    # tải vào kho riêng, chỉ họ truy xuất được và có hạn mức số tài liệu.
    owner_id: Optional[str] = None if user.get("role") in ("teacher", "admin") else user_id
    _prune_jobs()
    with _doc_jobs_lock:
        active = sum(
            1 for j in _doc_jobs.values()
            if j["user_id"] == user_id and j["status"] in _ACTIVE_STATUSES
        )
    if active >= MAX_ACTIVE_DOCS_PER_USER:
        raise HTTPException(429, "Bạn đang có nhiều tài liệu được xử lý. Vui lòng chờ xong rồi tải tiếp.")
    if owner_id is not None and len(list_private_documents(owner_id, CHROMA_DIR)) + active >= MAX_PRIVATE_DOCS_PER_STUDENT:
        raise HTTPException(
            429,
            f"Bạn đã đạt giới hạn {MAX_PRIVATE_DOCS_PER_STUDENT} tài liệu riêng. Hãy xóa bớt tài liệu cũ rồi tải tiếp.",
        )

    fd, temp_path = tempfile.mkstemp(prefix="suviet_upload_", suffix=".pdf")
    try:
        size = 0
        head = b""
        with os.fdopen(fd, "wb") as out:
            while chunk := file.file.read(1024 * 1024):
                if not head:
                    head = chunk[:5]
                size += len(chunk)
                if size > MAX_PDF_BYTES:
                    raise HTTPException(413, f"Tệp vượt quá {MAX_PDF_BYTES // 1024 // 1024} MB.")
                out.write(chunk)
        if size == 0 or head != b"%PDF-":
            raise HTTPException(422, "Tệp không phải PDF hợp lệ.")
        file_hash = file_sha256(temp_path)
    except BaseException:
        _remove_file(temp_path)
        raise

    now = time.time()
    job = {
        "id": uuid.uuid4().hex, "user_id": user_id, "name": name, "status": "queued",
        "pages": None, "eta_seconds": None, "error": None, "updated_at": now,
    }
    if _already_available(file_hash, owner_id):
        job["status"] = "duplicate"
        _remove_file(temp_path)
        with _doc_jobs_lock:
            _doc_jobs[job["id"]] = job
        return _public_job(job)

    with _doc_jobs_lock:
        _doc_jobs[job["id"]] = job
    _doc_executor.submit(_index_document, job["id"], temp_path, file_hash, name, owner_id)
    return _public_job(job)


@app.get("/api/documents")
def list_my_documents(user: dict = Depends(current_user)):
    """Tài liệu riêng của người dùng hiện tại (tài liệu chung không liệt kê ở đây)."""
    return list_private_documents(str(user["user_id"]), CHROMA_DIR)


@app.delete("/api/documents/{file_id}")
def delete_my_document(file_id: str, user: dict = Depends(current_user)):
    """Xóa một tài liệu riêng của chính người dùng. Không xóa được tài liệu chung hay của người khác."""
    retriever, vector_store = _rag_resources()
    removed = delete_private_documents(
        vector_store, retriever, str(user["user_id"]), CHROMA_DIR, file_hash=file_id
    )
    if not removed:
        raise HTTPException(404, "Không tìm thấy tài liệu của bạn.")
    return {"ok": True}


def purge_user_documents(user_id: str) -> None:
    """Dọn toàn bộ tài liệu riêng khi tài khoản bị xóa (không làm hỏng thao tác xóa nếu lỗi)."""
    try:
        retriever, vector_store = _rag_resources()
        delete_private_documents(vector_store, retriever, str(user_id), CHROMA_DIR)
    except Exception:
        log.exception("Không dọn được tài liệu riêng của %s", user_id)


@app.get("/api/documents/{job_id}")
def document_status(job_id: str, user: dict = Depends(current_user)):
    with _doc_jobs_lock:
        job = _doc_jobs.get(job_id)
        data = _public_job(job) if job and job["user_id"] == str(user["user_id"]) else None
    if data is None:
        raise HTTPException(404, "Không tìm thấy tác vụ.")
    return data


# ----------------------------------------------------------------------------
# Bài kiểm tra (exams do giáo viên tạo) và kết quả học tập
# ----------------------------------------------------------------------------
def _deadline_passed(exam: dict[str, Any]) -> bool:
    raw = exam.get("deadline")
    if not raw:
        return False
    try:
        d = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return False
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) > d


def _done_exam_ids(user_id: str) -> set[str]:
    rows = learning_results_col.find(
        {"user_id": user_id, "exam_id": {"$ne": None}}, {"_id": 0, "exam_id": 1}
    )
    return {str(r["exam_id"]) for r in rows}


@app.get("/api/quizzes")
def list_quizzes(user: dict = Depends(current_user)):
    done = _done_exam_ids(user["user_id"])
    exams = get_all_exams()
    out = []
    for e in exams:
        try:
            q = exam_to_quiz(e)
        except Exception:
            log.exception("Bỏ qua bài kiểm tra lỗi: %s", e.get("exam_id"))
            continue
        if q is None:
            log.warning("Bài %s không có câu hỏi hợp lệ", e.get("exam_id"))
        elif str(e.get("exam_id")) not in done:
            out.append(q)
    log.info("[quizzes] tổng=%d đã làm=%d trả về=%d", len(exams), len(done), len(out))
    return out


def _exam_created(e: dict[str, Any]) -> Optional[str]:
    raw = e.get("created_at")
    if raw:
        return str(raw)
    try:
        return e["_id"].generation_time.isoformat()
    except Exception:
        return None


@app.get("/api/assignments")
def list_assignments(user: dict = Depends(current_user)):
    """Bài giáo viên giao + trạng thái đã làm của học sinh này (cho chuông thông báo)."""
    done_ids = _done_exam_ids(user["user_id"])
    out = []
    for e in get_all_exams():
        pairs = parse_exam(e)
        if not pairs:
            continue
        eid = str(e["exam_id"])
        out.append({
            "id": eid,
            "quiz_id": f"exam:{eid}",
            "title": str(e.get("title") or "Bài kiểm tra"),
            "question_count": len(pairs),
            "created_at": _exam_created(e),
            "deadline": e.get("deadline"),
            "duration": e.get("duration_minutes"),
            "mode": "test" if e.get("mode") == "test" else "practice",
            "done": eid in done_ids,
        })
    return out

# Chênh lệch cho phép giữa đồng hồ client và server khi nộp bài kiểm tra (độ trễ mạng).
SUBMIT_GRACE_SECONDS = 20


def _parse_iso(raw: Any) -> Optional[datetime]:
    try:
        d = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _seconds_left(exam: dict[str, Any], started: Optional[str]) -> Optional[int]:
    """Số giây còn lại theo đồng hồ server: min(hết thời gian làm bài, hạn nộp). None = không giới hạn."""
    now = datetime.now(timezone.utc)
    limits: list[float] = []
    duration = exam.get("duration_minutes")
    if duration:
        begun = _parse_iso(started) if started else None
        limits.append(duration * 60 - ((now - begun).total_seconds() if begun else 0))
    end = _parse_iso(exam.get("deadline")) if exam.get("deadline") else None
    if end:
        limits.append((end - now).total_seconds())
    return max(0, int(min(limits))) if limits else None


@app.post("/api/quizzes/{exam_id}/start")
def start_quiz(exam_id: str, user: dict = Depends(current_user)):
    """Bắt đầu làm bài: với bài kiểm tra, server ghi giờ bắt đầu để không thể reset đồng hồ bằng cách tải lại trang."""
    exam = get_exam_by_id(exam_id)
    if not exam or not parse_exam(exam):
        raise HTTPException(404, "Không tìm thấy bài kiểm tra.")
    if str(exam_id) in _done_exam_ids(user["user_id"]):
        raise HTTPException(409, "Bạn đã nộp bài này rồi.")
    if _deadline_passed(exam):
        raise HTTPException(403, "Bài đã hết hạn nộp.")
    started = start_exam_attempt(str(exam_id), user["user_id"]) if exam.get("mode") == "test" else None
    left = _seconds_left(exam, started)
    if left is not None and left <= 0:
        raise HTTPException(403, "Đã hết thời gian làm bài.")
    return {"remaining_seconds": left}


class SubmitBody(BaseModel):
    answers: list[int] = Field(max_length=200)
    # Số lần học sinh rời khỏi bài trong chế độ kiểm tra (do trình duyệt báo; chỉ để giáo viên tham khảo).
    leaves: int = Field(default=0, ge=0, le=1000)


@app.post("/api/quizzes/{exam_id}/submit")
def submit_quiz(exam_id: str, body: SubmitBody, user: dict = Depends(current_user)):
    exam = get_exam_by_id(exam_id)
    pairs = parse_exam(exam) if exam else []
    if not exam or not pairs:
        raise HTTPException(404, "Không tìm thấy bài kiểm tra.")
    if str(exam_id) in _done_exam_ids(user["user_id"]):
        raise HTTPException(409, "Bạn đã nộp bài kiểm tra này rồi.")
    if _deadline_passed(exam):
        raise HTTPException(403, "Bài kiểm tra đã hết hạn nộp.")
    if exam.get("mode") == "test":
        # Bài kiểm tra: giờ làm bài do server tính, không tin đồng hồ ở trình duyệt.
        started = get_exam_attempt(str(exam_id), user["user_id"])
        if started is None:
            raise HTTPException(403, "Bạn chưa bắt đầu bài kiểm tra này.")
        duration = exam.get("duration_minutes")
        begun = _parse_iso(started)
        if duration and begun and (datetime.now(timezone.utc) - begun).total_seconds() > duration * 60 + SUBMIT_GRACE_SECONDS:
            raise HTTPException(403, "Đã hết thời gian làm bài, bài làm không được lưu.")
    if len(body.answers) != len(pairs):
        raise HTTPException(422, "Bài làm chưa hoàn chỉnh.")

    # Kiểm tra toàn bộ đáp án trước khi ghi bất kỳ thứ gì vào database.
    # -1 nghĩa là câu bỏ trống (khi hết giờ tự nộp).
    if not answers_are_valid(pairs, body.answers):
        raise HTTPException(422, "Đáp án không hợp lệ.")

    user_id = user["user_id"]
    score, review = grade(pairs, body.answers)

    # "Giành chỗ" trước bằng insert có unique index: nếu hai request nộp cùng lúc,
    # chỉ một request thành công, request còn lại nhận 409 và không ghi gì thêm.
    try:
        result = _store_result(
            user_id, str(exam.get("title") or "Bài kiểm tra"), score, len(pairs), exam_id=str(exam_id)
        )
    except DuplicateKeyError:
        raise HTTPException(409, "Bạn đã nộp bài kiểm tra này rồi.")

    saved_answers: dict[str, str] = {}
    for i, ((raw, _parsed), item) in enumerate(zip(pairs, review)):
        picked = item["picked"]
        # Giữ nguyên hành vi của app.py: thống kê chủ đề yếu + lưu đáp án đã chọn.
        save_quiz_result(user_id, raw.get("topic", "Lịch sử"), raw["question"], item["correct"])
        saved_answers[str(i)] = raw["options"][picked] if picked >= 0 else ""

    submit_exam(exam_id, user_id, saved_answers, score, len(pairs), body.leaves if exam.get("mode") == "test" else 0)
    hub.publish({"type": "submitted", "exam_id": str(exam_id)}, user_ids={str(user_id)})
    # Đáp án đúng và lời giải chỉ được trả về sau khi đã nộp bài.
    return {**result, "review": review}


class ResultBody(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    score: int = Field(ge=0, le=200)
    total: int = Field(ge=1, le=200)


def _store_result(user_id: str, title: str, score: int, total: int, exam_id: Optional[str] = None) -> dict[str, Any]:
    row = {"title": title, "score": score, "total": total, "date": now_iso()}
    learning_results_col.insert_one({"user_id": user_id, "exam_id": exam_id, **row})
    return row


@app.post("/api/results")
def add_result(body: ResultBody, user: dict = Depends(current_user)):
    """Lưu kết quả bài luyện tập mẫu (chấm ở frontend)."""
    if body.score > body.total:
        raise HTTPException(422, "Điểm không hợp lệ.")
    return _store_result(user["user_id"], body.title.strip(), body.score, body.total)


@app.get("/api/results")
def list_results(user: dict = Depends(current_user)):
    rows = (
        learning_results_col.find({"user_id": user["user_id"]}, {"_id": 0, "user_id": 0})
        .sort("_id", -1)
        .limit(50)
    )
    return list(rows)
