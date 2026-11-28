import io
import json
import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from pypdf import PdfReader

import uuid
from datetime import datetime, timezone
from typing import Optional

from core import rate_limit
from core.exam_llm import call_llm
from core.realtime import hub
from database.database import exams_col, now_iso

MAX_BYTES = 20 * 1024 * 1024
MAX_CHARS = 30000  # giới hạn độ dài tài liệu gửi cho AI


def extract_pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((p.extract_text() or "") for p in reader.pages)
    except Exception:
        raise HTTPException(status_code=400, detail="Không đọc được file PDF.")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def build_prompt(text: str, count: int, level: str, focus: str) -> str:
    focus_line = f"- Tập trung vào: {focus}\n" if focus else ""
    return f"""Bạn là giáo viên Lịch sử Việt Nam. Dựa HOÀN TOÀN vào tài liệu bên dưới, hãy soạn {count} câu hỏi trắc nghiệm, mức độ "{level}".
Yêu cầu:
- Mỗi câu có đúng 4 đáp án, chỉ có 1 đáp án đúng.
- Chỉ hỏi những điều có trong tài liệu, không bịa thêm.
- Đáp án sai phải hợp lý, không quá lộ liễu.
- Mỗi câu có phần giải thích ngắn (1-2 câu) dựa trên tài liệu.
- Vị trí đáp án đúng phải phân bố đều, không dồn vào một vị trí.
{focus_line}Chỉ trả về JSON hợp lệ, không thêm chữ nào khác, theo mẫu:
{{"title": "Tên bài kiểm tra", "questions": [{{"title": "Câu hỏi?", "options": ["A", "B", "C", "D"], "answer": 0, "explanation": "Giải thích"}}]}}
("answer" là chỉ số từ 0 đến 3 của đáp án đúng.)

TÀI LIỆU:
{text}"""


def clean_questions(items) -> list[dict]:
    out = []
    for q in items or []:
        if not isinstance(q, dict):
            continue
        opts = [str(o).strip() for o in q.get("options", [])]
        ans = q.get("answer")
        title = str(q.get("title", "")).strip()
        if len(opts) != 4 or not all(opts) or not title:
            continue
        if not isinstance(ans, int) or isinstance(ans, bool) or not 0 <= ans < 4:
            continue
        out.append({
            "title": title,
            "options": opts,
            "answer": ans,
            "explanation": str(q.get("explanation", "")).strip(),
        })
    return out


def parse_future_deadline(raw: Optional[str]) -> Optional[str]:
    """Hạn nộp (ISO 8601) -> chuỗi UTC; None nếu không đặt. Báo 400 nếu sai hoặc đã qua."""
    if not raw:
        return None
    try:
        d = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Hạn nộp không hợp lệ.")
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    if d <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Hạn nộp phải ở thời điểm trong tương lai.")
    return d.astimezone(timezone.utc).isoformat()


class ExamBody(BaseModel):
    title: str
    questions: list[dict]
    deadline: Optional[str] = None
    duration_minutes: Optional[int] = None
    mode: str = "practice"  # "test" = bài kiểm tra (khóa tab, có giờ) | "practice" = luyện tập


EXAM_MODES = ("test", "practice")


def build_router(current_user) -> APIRouter:
    """current_user: hàm Depends có sẵn trong file chính (trả về dict)."""
    router = APIRouter(prefix="/api/teacher/exams")

    def require_teacher(user: dict = Depends(current_user)):
        if user.get("role") not in ("teacher", "admin"):
            raise HTTPException(status_code=403, detail="Không có quyền truy cập.")
        return user

    @router.post("/generate")
    def generate(
        file: UploadFile = File(...),
        count: int = Form(10),
        level: str = Form("Trung bình"),
        focus: str = Form(""),
        user: dict = Depends(require_teacher),
    ):
        rate_limit.check("generate:" + str(user["user_id"]), 10, 600, "tạo đề")
        if not (file.filename or "").lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Chỉ hỗ trợ file PDF.")
        data = file.file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(status_code=400, detail="File quá lớn (tối đa 20MB).")

        text = extract_pdf_text(data)
        if len(text) < 200:
            raise HTTPException(
                status_code=400,
                detail="Không đọc được chữ trong PDF. Có thể đây là file ảnh scan, hãy dùng file có thể bôi đen chữ.",
            )

        count = max(3, min(count, 20))
        if level not in ("Cơ bản", "Trung bình", "Nâng cao"):
            level = "Trung bình"

        try:
            raw = call_llm(build_prompt(text[:MAX_CHARS], count, level, focus.strip()[:200]))
        except Exception as exc:
            print(f"[EXAM] Lỗi gọi Gemini: {exc}")
            raise HTTPException(status_code=502, detail="AI chưa phản hồi được (có thể hết hạn mức). Vui lòng thử lại sau.")

        match = re.search(r"\{.*\}", raw, re.S)
        try:
            parsed = json.loads(match.group(0)) if match else {}
        except ValueError:
            parsed = {}
        questions = clean_questions(parsed.get("questions"))
        if not questions:
            raise HTTPException(status_code=502, detail="AI chưa soạn được đề. Hãy thử lại.")
        return {"title": str(parsed.get("title", "")).strip(), "questions": questions}

    @router.post("")
    def publish(body: ExamBody, user: dict = Depends(require_teacher)):
        title = body.title.strip()
        questions = clean_questions(body.questions)
        if not title:
            raise HTTPException(status_code=400, detail="Hãy đặt tên cho bài kiểm tra.")
        if not questions:
            raise HTTPException(status_code=400, detail="Bài kiểm tra cần ít nhất 1 câu hỏi hợp lệ.")
        deadline = parse_future_deadline(body.deadline)
        duration = body.duration_minutes
        if duration is not None and not 1 <= duration <= 300:
            raise HTTPException(status_code=400, detail="Thời gian làm bài phải từ 1 đến 300 phút.")
        mode = body.mode if body.mode in EXAM_MODES else None
        if mode is None:
            raise HTTPException(status_code=400, detail="Loại bài không hợp lệ.")
        if mode == "test" and duration is None:
            raise HTTPException(status_code=400, detail="Bài kiểm tra cần đặt thời gian làm bài.")
        exams_col.insert_one({
            "exam_id": uuid.uuid4().hex,
            "title": title,
            "created_by": str(user["user_id"]),
            "created_at": now_iso(),
            "deadline": deadline,
            "duration_minutes": duration,
            "mode": mode,
            "questions": [
                {
                    "question": q["title"],
                    "options": q["options"],
                    "correct_answer": "ABCD"[q["answer"]],
                    "topic": "Lịch sử",
                    "explanation": q["explanation"],
                }
                for q in questions
            ],
        })
        hub.publish(
            {"type": "exam_published", "title": title, "deadline": deadline, "duration": duration, "mode": mode},
            roles={"student"},
        )
        return {"ok": True}

    @router.get("")
    def list_mine(user: dict = Depends(require_teacher)):
        rows = exams_col.find(
            {"created_by": str(user["user_id"])}, {"_id": 0}
        ).sort("created_at", -1)
        return [
            {
                "id": r["exam_id"],
                "title": r.get("title", ""),
                "question_count": len(r.get("questions") or []),
                "created_at": r.get("created_at"),
                "deadline": r.get("deadline"),
                "duration_minutes": r.get("duration_minutes"),
                "mode": r.get("mode") or "practice",
            }
            for r in rows
        ]

    return router