import os
import re
from google import genai
from dotenv import load_dotenv

from core.llm_utils import generate_json

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def is_history_document(text_sample):
    prompt = f"""Đoạn văn bản sau có thuộc lĩnh vực Lịch sử không (sự kiện lịch sử, nhân vật lịch sử, giai đoạn lịch sử...)?

Đoạn văn bản:
{text_sample[:2000]}

Trả lời CHÍNH XÁC một từ duy nhất: "YES" nếu là tài liệu Lịch sử, "NO" nếu không phải.
"""
    response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
    # Chỉ xét từ đầu tiên để tránh nhầm khi mô hình giải thích dài dòng.
    answer = (response.text or "").strip().upper()
    return answer.startswith("YES")


LETTERS = "ABCD"


def normalize_questions(raw):
    """Chuẩn hóa và loại bỏ câu hỏi lỗi do mô hình sinh ra.

    Đảm bảo mỗi câu có đúng 4 đáp án dạng "A. ...", correct_answer là
    một chữ cái A-D, và topic không rỗng. Việc chấm điểm trong app.py
    dựa vào ký tự đầu của đáp án nên dữ liệu phải đúng định dạng này.
    """
    if isinstance(raw, dict):
        raw = raw.get("questions", [])
    if not isinstance(raw, list):
        raise ValueError("Định dạng câu hỏi không hợp lệ.")

    valid = []
    for item in raw:
        if not isinstance(item, dict):
            continue

        question = str(item.get("question", "")).strip()
        options = item.get("options")
        if not question or not isinstance(options, list) or len(options) != 4:
            continue

        texts = [
            re.sub(r"^\s*[A-Da-d][\.\)\:]\s*", "", str(opt)).strip()
            for opt in options
        ]
        clean_options = [f"{LETTERS[i]}. {t}" for i, t in enumerate(texts)]

        # Chấp nhận "B", "b", "B." hoặc "B. nội dung"; nếu mô hình trả về
        # nguyên văn đáp án thì đối chiếu với nội dung các lựa chọn.
        answer = str(item.get("correct_answer", "")).strip()
        letter = None
        match = re.match(r"^([A-Da-d])(?:[\.\)\:]|\s*$)", answer)
        if match:
            letter = match.group(1).upper()
        else:
            for idx, text in enumerate(texts):
                if text and text.lower() == answer.lower():
                    letter = LETTERS[idx]
                    break
        if letter is None:
            continue

        valid.append({
            "question": question,
            "options": clean_options,
            "correct_answer": letter,
            "topic": str(item.get("topic") or "Lịch sử").strip() or "Lịch sử",
        })

    if not valid:
        raise ValueError("Mô hình chưa tạo được câu hỏi hợp lệ. Hãy thử lại.")
    return valid


def generate_exam_questions(context, num_questions=5):
    prompt = f"""Dựa vào đoạn tài liệu sau, hãy tạo {num_questions} câu hỏi trắc nghiệm cho bài kiểm tra.

Tài liệu:
{context}

Hãy chia các câu hỏi vào 2-3 chủ đề chính. Các câu cùng nhóm phải dùng ĐÚNG CÙNG MỘT tên chủ đề (viết giống hệt nhau từng ký tự).
Trả về CHÍNH XÁC theo định dạng JSON, không thêm text nào khác ngoài JSON:
[
  {{
    "question": "...",
    "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
    "correct_answer": "A",
    "topic": "Tên chủ đề ngắn gọn"
  }}
]
"""
    return normalize_questions(generate_json(client, prompt))