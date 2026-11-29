"""Gọi mô hình ngôn ngữ: Gemini (mặc định) hoặc Claude, chọn bằng biến môi trường.

    LLM_PROVIDER=gemini | anthropic
    LLM_MODEL=...        model chính (sinh câu trả lời, soạn đề)
    LLM_FAST_MODEL=...   model rẻ cho tác vụ ngắn (phân loại chủ đề, viết lại câu hỏi)
    VIDEO_MODEL=...      model Gemini đọc video YouTube (mặc định gemini-2.5-flash)

Embedding (store.py) luôn dùng Gemini, nên GEMINI_API_KEY luôn cần.
Các hàm ở đây ném exception khi lỗi (hết quota, mất mạng...); nơi gọi tự quyết định xử lý.
"""
import json
import os
import re
from typing import Any

from dotenv import load_dotenv

from backend.config import PROJECT_ROOT

# Nạp .env ngay tại đây: dùng riêng module này (script, công cụ eval) vẫn thấy khóa API.
load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_MODELS = {
    "gemini": {"main": "gemini-2.5-flash", "fast": "gemini-2.5-flash"},
    "anthropic": {"main": "claude-sonnet-5-5", "fast": "claude-haiku-5-5"},
}
MAX_OUTPUT_TOKENS = 8192
TIMEOUT_SECONDS = 100

_clients: dict[str, Any] = {}


def provider() -> str:
    """Đọc env mỗi lần gọi để đổi .env chỉ cần khởi động lại server."""
    name = (os.getenv("LLM_PROVIDER") or "gemini").strip().lower()
    if name not in DEFAULT_MODELS:
        raise RuntimeError(f"LLM_PROVIDER='{name}' không hợp lệ. Chọn một trong: {', '.join(DEFAULT_MODELS)}.")
    return name


def model_name(fast: bool = False) -> str:
    override = os.getenv("LLM_FAST_MODEL" if fast else "LLM_MODEL", "").strip()
    return override or DEFAULT_MODELS[provider()]["fast" if fast else "main"]


def _require_key(env_name: str) -> str:
    key = os.getenv(env_name, "").strip()
    if not key:
        raise RuntimeError(f"Chưa cấu hình {env_name} trong file .env.")
    return key


def _gemini():
    if "gemini" not in _clients:
        from google import genai

        _clients["gemini"] = genai.Client(api_key=_require_key("GEMINI_API_KEY"))
    return _clients["gemini"]


def _anthropic():
    if "anthropic" not in _clients:
        try:
            import anthropic
        except ImportError as exc:
            raise RuntimeError("Thiếu thư viện: pip install anthropic") from exc
        _clients["anthropic"] = anthropic.Anthropic(api_key=_require_key("ANTHROPIC_API_KEY"), timeout=TIMEOUT_SECONDS)
    return _clients["anthropic"]


def generate_text(prompt: str, temperature: float = 0.2, fast: bool = False, model: str = "") -> str:
    """Gửi prompt, nhận văn bản thuần."""
    model = model or model_name(fast)

    if provider() == "anthropic":
        # Không truyền temperature: dùng mặc định của model (tham số chỉ áp dụng cho Gemini).
        message = _anthropic().messages.create(
            model=model,
            max_tokens=MAX_OUTPUT_TOKENS,
            messages=[{"role": "user", "content": str(prompt)}],
        )
        return "".join(
            getattr(block, "text", "") for block in message.content if getattr(block, "type", "text") == "text"
        )

    from google.genai import types

    response = _gemini().models.generate_content(
        model=model, contents=str(prompt), config=types.GenerateContentConfig(temperature=temperature)
    )
    return response.text or ""


def generate_json(prompt: str, fast: bool = False, model: str = "") -> Any:
    """Gửi prompt yêu cầu JSON, trả về dữ liệu đã parse."""
    model = model or model_name(fast)

    if provider() == "anthropic":
        text = generate_text(str(prompt) + "\n\nChỉ trả về JSON hợp lệ, không kèm giải thích hay code fence.", model=model)
        return parse_json(text)

    from google.genai import types

    response = _gemini().models.generate_content(
        model=model, contents=str(prompt), config=types.GenerateContentConfig(response_mime_type="application/json")
    )
    return parse_json(response.text)


def generate_json_from_youtube(url: str, prompt: str) -> Any:
    """Gemini xem một video YouTube CÔNG KHAI rồi trả lời prompt dưới dạng JSON.

    Luôn dùng Gemini (Claude không đọc được video), model chọn bằng VIDEO_MODEL.
    Gói miễn phí của Gemini giới hạn tổng thời lượng video YouTube mỗi ngày.

    KHÔNG bật chế độ JSON (response_mime_type) ở đây: request có video YouTube bị API trả
    "JSON mode is not enabled for api version v1". Prompt đã yêu cầu chỉ trả JSON,
    và parse_json() đọc được JSON kể cả khi có code fence hay chữ thừa.
    """
    from google.genai import types

    model = os.getenv("VIDEO_MODEL", "").strip() or DEFAULT_MODELS["gemini"]["main"]
    response = _gemini().models.generate_content(
        model=model,
        contents=types.Content(parts=[
            types.Part(file_data=types.FileData(file_uri=url)),
            types.Part(text=str(prompt)),
        ]),
    )
    return parse_json(response.text)


def parse_json(text: Any) -> Any:
    """Đọc JSON từ phản hồi của LLM, chịu được code fence ```json ... ``` và chữ thừa xung quanh."""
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

    # Thử khối [...] hoặc {...} ngoài cùng, khối nào mở sớm hơn thử trước.
    spans = []
    for open_ch, close_ch in (("[", "]"), ("{", "}")):
        start, end = cleaned.find(open_ch), cleaned.rfind(close_ch)
        if start != -1 and end > start:
            spans.append((start, end))
    for start, end in sorted(spans):
        try:
            return json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError:
            continue
    raise ValueError("Không đọc được JSON từ phản hồi của mô hình.")


def generate_json_from_video(video_url: str, prompt: str, model: str = "") -> Any:
    """Cho Gemini "xem" một video YouTube công khai rồi trả về JSON.

    Luôn dùng Gemini (Claude không nhận video), model đặt bằng LLM_VIDEO_MODEL.
    Hạn mức gói miễn phí của Gemini: tổng cộng khoảng 8 giờ video YouTube mỗi ngày.
    """
    from google.genai import types

    model = model or os.getenv("LLM_VIDEO_MODEL", "").strip() or DEFAULT_MODELS["gemini"]["main"]
    config: dict[str, Any] = {"response_mime_type": "application/json"}
    if hasattr(types, "MediaResolution"):
        # Độ phân giải khung hình thấp: đủ để đọc chữ/bản đồ cơ bản, tốn ít token hơn nhiều.
        config["media_resolution"] = types.MediaResolution.MEDIA_RESOLUTION_LOW
    response = _gemini().models.generate_content(
        model=model,
        contents=types.Content(parts=[
            types.Part(file_data=types.FileData(file_uri=video_url)),
            types.Part(text=str(prompt)),
        ]),
        config=types.GenerateContentConfig(**config),
    )
    return parse_json(response.text)
