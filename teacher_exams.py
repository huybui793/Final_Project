import io
import json
import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from pypdf import PdfReader

# SỬA 1: import get_current_user và truy cập database giống các router khác của bạn

router = APIRouter(prefix="/api/teacher/exams")

MAX_BYTES = 20 * 1024 * 1024
MAX_CHARS = 30000  # giới hạn độ dài tài liệu gửi cho AI


def require_teacher(user=Depends(get_current_user)):
    if user.role not in ("teacher", "admin"):
        raise HTTPException(status_code=403, detail="Không có quyền truy cập.")
    return user


def call_llm(prompt: str) -> str:
    # SỬA 2: gọi AI giống đoạn code trong /api/chat của bạn,
    # nhận prompt và trả về chuỗi văn bản của AI
    raise NotImplementedError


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


@router.post("/generate")
def generate(
    file: UploadFile = File(...),
    count: int = Form(10),
    level: str = Form("Trung bình"),
    focus: str = Form(""),
    user=Depends(require_teacher),
):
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

    raw = call_llm(build_prompt(text[:MAX_CHARS], count, level, focus.strip()[:200]))
    match = re.search(r"\{.*\}", raw, re.S)
    try:
        parsed = json.loads(match.group(0)) if match else {}
    except ValueError:
        parsed = {}
    questions = clean_questions(parsed.get("questions"))
    if not questions:
        raise HTTPException(status_code=502, detail="AI chưa soạn được đề. Hãy thử lại.")
    return {"title": str(parsed.get("title", "")).strip(), "questions": questions}


class ExamBody(BaseModel):
    title: str
    questions: list[dict]


@router.post("")
def publish(body: ExamBody, user=Depends(require_teacher)):
    title = body.title.strip()
    questions = clean_questions(body.questions)
    if not title:
        raise HTTPException(status_code=400, detail="Hãy đặt tên cho bài kiểm tra.")
    if not questions:
        raise HTTPException(status_code=400, detail="Bài kiểm tra cần ít nhất 1 câu hỏi hợp lệ.")
    # SỬA 3: lưu bài vào database với: owner = user.id, title, questions (dạng JSON), published = True
    # đặt cùng nơi/định dạng mà /api/quizzes hiện đang đọc (xem phần "Quan trọng" bên dưới)
    return {"ok": True}


@router.get("")
def list_mine(user=Depends(require_teacher)):
    # SỬA 4: lấy các bài do user này tạo, trả về dạng:
    # [{"id": ..., "title": ..., "question_count": len(questions), "created_at": ...}]
    return []