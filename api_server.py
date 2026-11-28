"""REST API cho frontend Next.js (Sử Việt).

Lớp mỏng này chỉ gọi lại code sẵn có của dự án (database.database,
core.rag_pipeline, core.pdf_process, auth); không thay thế logic nào.
Streamlit app.py vẫn chạy độc lập như trước.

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
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

from auth import is_valid_email, validate_password  # noqa: E402
from core.pdf_process import (  # noqa: E402
    add_documents_to_retriever,
    create_retriever,
    create_vector_store,
    file_sha256,
    is_file_indexed,
    load_and_split_pdf,
    mark_file_indexed,
)
from core.rag_pipeline import answer_question  # noqa: E402
from database.database import (  # noqa: E402
    db,
    get_all_exams,
    get_exam_by_id,
    get_user_by_id,
    now_iso,
    register_user,
    save_quiz_result,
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
    user_id, _name, _role = verify_login(body.email, body.password)
    if not user_id:
        raise HTTPException(401, "Email hoặc mật khẩu không đúng.")
    user = get_user_by_id(user_id)
    return {"token": _issue_token(user_id), "user": _profile(user)}


@app.post("/api/auth/register")
def register(body: RegisterBody):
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

app.include_router(build_admin_router(current_user))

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
    retriever, vector_store = _rag_resources()
    result = answer_question(retriever, vector_store, body.message.strip())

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
# Dùng lại đúng luồng của app.py (Streamlit): băm SHA-256 để không nạp trùng,
# load_and_split_pdf -> add_documents_to_retriever -> mark_file_indexed.
# Việc nạp chạy nền vì tài liệu dài có thể phải chờ khi chạm quota embedding (retry có backoff)
# (tránh vượt quota embedding của Gemini), nên tài liệu dài có thể mất vài phút.
# Frontend gửi file rồi hỏi lại trạng thái bằng GET /api/documents/{id}.
log = logging.getLogger("uvicorn.error")

MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_PDF_PAGES = 100
MAX_ACTIVE_DOCS_PER_USER = 3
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


def _index_document(job_id: str, temp_path: str, file_hash: str, name: str) -> None:
    """Chạy trong worker nền."""
    try:
        _update_job(job_id, status="processing")
        # Có thể một job khác vừa nạp cùng file này trong lúc chờ tới lượt.
        if is_file_indexed(file_hash, CHROMA_DIR):
            _update_job(job_id, status="duplicate")
            return

        documents = load_and_split_pdf(temp_path, display_name=name)
        if not any((d.page_content or "").strip() for d in documents):
            raise ValueError("PDF không có văn bản đọc được (có thể là bản scan).")
        if len(documents) > MAX_PDF_PAGES:
            raise ValueError(f"Tài liệu quá dài (tối đa {MAX_PDF_PAGES} trang mỗi lần).")
        _update_job(
            job_id,
            pages=len(documents),
            eta_seconds=math.ceil(len(documents) / BATCH_PAGES) * SECONDS_PER_BATCH,
        )

        retriever, _ = _rag_resources()
        add_documents_to_retriever(retriever, documents)
        mark_file_indexed(file_hash, name, CHROMA_DIR)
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
    name = Path(file.filename or "").name[:150]  # chỉ giữ tên file, bỏ đường dẫn
    if not name.lower().endswith(".pdf"):
        raise HTTPException(415, "Chỉ hỗ trợ tệp PDF.")

    user_id = str(user["user_id"])
    _prune_jobs()
    with _doc_jobs_lock:
        active = sum(
            1 for j in _doc_jobs.values()
            if j["user_id"] == user_id and j["status"] in _ACTIVE_STATUSES
        )
    if active >= MAX_ACTIVE_DOCS_PER_USER:
        raise HTTPException(429, "Bạn đang có nhiều tài liệu được xử lý. Vui lòng chờ xong rồi tải tiếp.")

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
    if is_file_indexed(file_hash, CHROMA_DIR):
        job["status"] = "duplicate"
        _remove_file(temp_path)
        with _doc_jobs_lock:
            _doc_jobs[job["id"]] = job
        return _public_job(job)

    with _doc_jobs_lock:
        _doc_jobs[job["id"]] = job
    _doc_executor.submit(_index_document, job["id"], temp_path, file_hash, name)
    return _public_job(job)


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
def _option_text(option: Any) -> str:
    return re.sub(r"^[A-Da-d][\.\)]\s*", "", str(option)).strip()


def _parse_exam(exam: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Trả về [(câu gốc trong MongoDB, câu đã chuẩn hoá cho frontend)], bỏ câu lỗi."""
    pairs = []
    for raw in exam.get("questions") or []:
        options = [_option_text(o) for o in raw.get("options") or []]
        letter = str(raw.get("correct_answer", "")).strip()[:1].upper()
        answer = ord(letter) - 65 if letter else -1
        if len(options) < 2 or not 0 <= answer < len(options):
            continue
        pairs.append((raw, {
            "title": str(raw.get("question", "")),
            "options": options,
            "answer": answer,
            "explanation": "",
        }))
    return pairs


def _exam_to_quiz(exam: dict[str, Any]) -> Optional[dict[str, Any]]:
    pairs = _parse_exam(exam)
    if not pairs:
        return None
    return {
        "id": f"exam:{exam['exam_id']}",
        "title": str(exam.get("title") or "Bài kiểm tra"),
        "category": "Bài kiểm tra",
        "level": "Giáo viên giao",
        "deadline": exam.get("deadline"),
        "duration": exam.get("duration_minutes"),
        "questions": [parsed for _, parsed in pairs],
    }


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
            q = _exam_to_quiz(e)
        except Exception:
            log.exception("Bỏ qua bài kiểm tra lỗi: %s", e.get("exam_id"))
            continue
        if q is None:
            log.warning("Bài %s không có câu hỏi hợp lệ", e.get("exam_id"))
        elif str(e.get("exam_id")) not in done:
            out.append(q)
    log.info("[quizzes] tổng=%d đã làm=%d trả về=%d", len(exams), len(done), len(out))
    return out





@app.get("/api/assignments")
def list_assignments(user: dict = Depends(current_user)):
    """Bài giáo viên giao + trạng thái đã làm của học sinh này (cho chuông thông báo)."""
    rows = list(
        learning_results_col.find(
            {"user_id": user["user_id"]}, {"_id": 0, "exam_id": 1, "title": 1}
        )
    )
    done_ids = {str(r["exam_id"]) for r in rows if r.get("exam_id")}
    out = []
    for e in get_all_exams():
        pairs = _parse_exam(e)
        if not pairs:
            continue
        eid = str(e["exam_id"])
        title = str(e.get("title") or "Bài kiểm tra")
        out.append({
            "id": eid,
            "quiz_id": f"exam:{eid}",
            "title": title,
            "question_count": len(pairs),
            "created_at": _exam_created(e),
            "deadline": e.get("deadline"),
            "duration": e.get("duration_minutes"),
            "done": eid in done_ids,
        })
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
        pairs = _parse_exam(e)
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
            "done": eid in done_ids,
        })
    return out

class SubmitBody(BaseModel):
    answers: list[int] = Field(max_length=200)


@app.post("/api/quizzes/{exam_id}/submit")
def submit_quiz(exam_id: str, body: SubmitBody, user: dict = Depends(current_user)):
    exam = get_exam_by_id(exam_id)
    pairs = _parse_exam(exam) if exam else []
    if not exam or not pairs:
        raise HTTPException(404, "Không tìm thấy bài kiểm tra.")
    if str(exam_id) in _done_exam_ids(user["user_id"]):
        raise HTTPException(409, "Bạn đã nộp bài kiểm tra này rồi.")
    if _deadline_passed(exam):
        raise HTTPException(403, "Bài kiểm tra đã hết hạn nộp.")
    if len(body.answers) != len(pairs):
        raise HTTPException(422, "Bài làm chưa hoàn chỉnh.")

    # Kiểm tra toàn bộ đáp án trước khi ghi bất kỳ thứ gì vào database.
    # -1 nghĩa là câu bỏ trống (khi hết giờ tự nộp).
    if any(not -1 <= a < len(parsed["options"]) for (_, parsed), a in zip(pairs, body.answers)):
        raise HTTPException(422, "Đáp án không hợp lệ.")

    user_id = user["user_id"]
    score = 0
    saved_answers: dict[str, str] = {}
    for i, ((raw, parsed), picked) in enumerate(zip(pairs, body.answers)):
        correct = picked == parsed["answer"]
        score += int(correct)
        # Giữ nguyên hành vi của app.py: thống kê chủ đề yếu + lưu đáp án đã chọn.
        save_quiz_result(user_id, raw.get("topic", "Lịch sử"), raw["question"], correct)
        saved_answers[str(i)] = raw["options"][picked] if picked >= 0 else ""

    submit_exam(exam_id, user_id, saved_answers, score, len(pairs))
    result = _store_result(
        user_id, str(exam.get("title") or "Bài kiểm tra"), score, len(pairs), exam_id=str(exam_id)
    )
    hub.publish({"type": "submitted", "exam_id": str(exam_id)}, user_ids={str(user_id)})
    return result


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
