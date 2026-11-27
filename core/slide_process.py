import os
from io import BytesIO
from google import genai
from dotenv import load_dotenv
from pptx import Presentation

from core.llm_utils import generate_json

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def generate_slides(context, topic, num_slides=6):
    prompt = f"""Dựa vào tài liệu sau, hãy soạn bộ slide thuyết trình về chủ đề "{topic}" gồm {num_slides} slide.
Slide đầu là slide giới thiệu, slide cuối là slide tóm tắt. Mỗi slide có tiêu đề ngắn và 3 đến 4 ý, chi tiết không quá 100 từ.
Chỉ dùng thông tin có trong tài liệu.

Tài liệu:
{context}

Trả về CHÍNH XÁC theo định dạng JSON, không thêm text nào khác:
[
  {{"title": "...", "bullets": ["...", "...", "..."]}}
]
"""
    return normalize_slides(generate_json(client, prompt))


def normalize_slides(raw):
    """Giữ lại các slide hợp lệ (có tiêu đề và danh sách ý dạng chuỗi)."""
    if isinstance(raw, dict):
        raw = raw.get("slides", [])
    if not isinstance(raw, list):
        raise ValueError("Định dạng slide không hợp lệ.")

    slides = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()
        bullets = item.get("bullets")
        if not title or not isinstance(bullets, list):
            continue
        bullets = [str(b).strip() for b in bullets if str(b).strip()]
        slides.append({"title": title, "bullets": bullets})

    if not slides:
        raise ValueError("Mô hình chưa tạo được slide hợp lệ. Hãy thử lại.")
    return slides


def build_pptx(slides, deck_title):
    prs = Presentation()

    cover = prs.slides.add_slide(prs.slide_layouts[0])
    cover.shapes.title.text = deck_title
    cover.placeholders[1].text = "Trợ lý học tập Lịch sử AI"

    for s in slides:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = s["title"]
        body = slide.placeholders[1].text_frame
        body.text = s["bullets"][0] if s["bullets"] else ""
        for bullet in s["bullets"][1:]:
            body.add_paragraph().text = bullet

    buffer = BytesIO()
    prs.save(buffer)
    return buffer.getvalue()