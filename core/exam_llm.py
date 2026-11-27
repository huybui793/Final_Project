import os

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

MODEL_NAME = "gemini-2.5-flash"


def call_llm(prompt: str) -> str:
    """Gọi Gemini và trả về văn bản thuần."""
    llm = ChatGoogleGenerativeAI(
        model=MODEL_NAME,
        temperature=0.4,
        google_api_key=os.getenv("GEMINI_API_KEY"),
        timeout=100,
    )
    answer = llm.invoke(prompt).content

    # Một số phiên bản trả về danh sách thay vì chuỗi
    if isinstance(answer, list):
        answer = "\n".join(
            item.get("text", str(item)) if isinstance(item, dict) else str(item)
            for item in answer
        )
    return str(answer)