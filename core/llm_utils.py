"""Tiện ích dùng chung cho các lời gọi Gemini trả về JSON."""
import json
import re


MODEL_NAME = "gemini-2.5-flash"


def parse_json_response(text):
    """Đọc JSON từ phản hồi LLM, chịu được code fence và văn bản thừa."""
    if text is None or not str(text).strip():
        raise ValueError("Mô hình trả về phản hồi rỗng.")

    cleaned = str(text).strip()

    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Tìm khối JSON ngoài cùng, ưu tiên ký tự mở xuất hiện sớm hơn.
    candidates = []
    for open_ch, close_ch in (("[", "]"), ("{", "}")):
        start, end = cleaned.find(open_ch), cleaned.rfind(close_ch)
        if start != -1 and end > start:
            candidates.append((start, end))

    for start, end in sorted(candidates):
        try:
            return json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError:
            continue

    raise ValueError("Không đọc được JSON từ phản hồi của mô hình.")


def generate_json(client, prompt, model=MODEL_NAME):
    """Gọi Gemini ở chế độ JSON và trả về dữ liệu đã parse."""
    from google.genai import types

    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json"
        ),
    )
    return parse_json_response(response.text)
