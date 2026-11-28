"""Gọi LLM để soạn đề (provider chọn bằng LLM_PROVIDER, xem core/llm_provider.py)."""
from dotenv import load_dotenv

from core.llm_provider import generate_text

load_dotenv()


def call_llm(prompt: str) -> str:
    """Gọi LLM và trả về văn bản thuần."""
    return generate_text(prompt, temperature=0.4)
