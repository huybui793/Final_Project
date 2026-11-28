"""Lớp gọi LLM dùng chung: chọn Gemini hoặc Claude bằng biến môi trường.

    LLM_PROVIDER=gemini      (mặc định)  cần GEMINI_API_KEY
    LLM_PROVIDER=anthropic               cần ANTHROPIC_API_KEY
    LLM_MODEL=...            (tuỳ chọn) model sinh câu trả lời / soạn đề
    LLM_FAST_MODEL=...       (tuỳ chọn) model rẻ cho tác vụ ngắn (phân loại chủ đề)

Embedding và vector store (core/pdf_process.py) vẫn dùng Gemini, nên GEMINI_API_KEY
luôn cần cho việc nạp tài liệu và truy xuất, dù LLM_PROVIDER là gì. Đổi model
embedding sẽ buộc index lại toàn bộ tài liệu nên không nằm trong lớp này.
"""
import os

from core.llm_utils import parse_json_response

DEFAULTS = {
    "gemini": {"model": "gemini-2.5-flash", "fast": "gemini-2.5-flash"},
    "anthropic": {"model": "claude-sonnet-5-5", "fast": "claude-haiku-5-5"},
}
MAX_OUTPUT_TOKENS = 8192
TIMEOUT_SECONDS = 100

_clients = {}


def provider():
    # Để trống trong .env (LLM_PROVIDER=) cũng được hiểu là mặc định.
    name = (os.getenv("LLM_PROVIDER") or "gemini").strip().lower()
    if name not in DEFAULTS:
        raise RuntimeError(
            f"LLM_PROVIDER='{name}' không hợp lệ. Chọn một trong: {', '.join(DEFAULTS)}."
        )
    return name


def model_name(fast=False):
    """Tên model đang dùng (đọc env mỗi lần gọi nên đổi .env chỉ cần khởi động lại)."""
    override = os.getenv("LLM_FAST_MODEL" if fast else "LLM_MODEL", "").strip()
    return override or DEFAULTS[provider()]["fast" if fast else "model"]


def _require_key(env_name):
    key = os.getenv(env_name, "").strip()
    if not key:
        raise RuntimeError(f"Chưa cấu hình {env_name} trong file .env.")
    return key


def _gemini_client():
    if "gemini" not in _clients:
        from google import genai

        _clients["gemini"] = genai.Client(api_key=_require_key("GEMINI_API_KEY"))
    return _clients["gemini"]


def _anthropic_client():
    if "anthropic" not in _clients:
        try:
            import anthropic
        except ImportError as exc:
            raise RuntimeError("Thiếu thư viện: pip install anthropic") from exc

        _clients["anthropic"] = anthropic.Anthropic(
            api_key=_require_key("ANTHROPIC_API_KEY"), timeout=TIMEOUT_SECONDS
        )
    return _clients["anthropic"]


def generate_text(prompt, temperature=0.2, model=None, fast=False):
    """Gọi LLM và trả về văn bản thuần. Ném exception khi lỗi (hết quota, mất mạng...)."""
    model = model or model_name(fast)

    if provider() == "anthropic":
        # SDK Anthropic mới không nhận tham số `temperature` trong messages.create,
        # nên bỏ qua tại đây (model dùng nhiệt độ mặc định). Tham số vẫn có tác dụng với Gemini.
        message = _anthropic_client().messages.create(
            model=model,
            max_tokens=MAX_OUTPUT_TOKENS,
            messages=[{"role": "user", "content": str(prompt)}],
        )
        return "".join(
            getattr(block, "text", "") for block in message.content
            if getattr(block, "type", "text") == "text"
        )

    from google.genai import types

    response = _gemini_client().models.generate_content(
        model=model,
        contents=str(prompt),
        config=types.GenerateContentConfig(temperature=temperature),
    )
    return response.text or ""


def generate_json(prompt, model=None, fast=False):
    """Gọi LLM ở chế độ JSON và trả về dữ liệu đã parse."""
    model = model or model_name(fast)

    if provider() == "anthropic":
        text = generate_text(
            str(prompt) + "\n\nChỉ trả về JSON hợp lệ, không kèm giải thích hay code fence.",
            model=model,
        )
        return parse_json_response(text)

    from google.genai import types

    response = _gemini_client().models.generate_content(
        model=model,
        contents=str(prompt),
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return parse_json_response(response.text)
