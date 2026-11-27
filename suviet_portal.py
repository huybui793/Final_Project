"""Cau noi giao dien Su Viet voi backend hien tai cua FinalProject.

Dung cac ham co trong core.pdf_process cua project:
- create_vector_store
- create_retriever
- load_and_split_pdf
- add_documents_to_retriever

Chi goi render_suviet_portal() sau khi app.py da xac thuc user.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

from core.pdf_process import (
    add_documents_to_retriever,
    create_retriever,
    create_vector_store,
    file_sha256,
    is_file_indexed,
    load_and_split_pdf,
    mark_file_indexed,
)
from core.rag_pipeline import answer_question
from database.database import (
    add_message,
    get_messages,
    get_practice_results,
    save_practice_result,
    update_chat_title,
)
from ui_router import render_suviet_page, set_suviet_page

PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"


def _current_user_id() -> Any:
    return st.session_state.get("user_id")


def _current_role() -> str:
    return str(
        st.session_state.get("user_role")
        or st.session_state.get("role")
        or "student"
    ).strip().lower()


def _ensure_rag_resources():
    """Reuse existing Chroma/retriever from app.py, creating only if needed."""
    if st.session_state.get("vector_store") is None:
        st.session_state.vector_store = create_vector_store()
    if st.session_state.get("retriever") is None:
        st.session_state.retriever = create_retriever(
            st.session_state.vector_store
        )
    return st.session_state.retriever, st.session_state.vector_store


def _persist_turn(prompt: str, answer: str) -> None:
    """Lưu một lượt hỏi-đáp vào MongoDB để lịch sử chat không bị mất khi tải lại."""
    chat_id = st.session_state.get("current_chat_id")
    if not chat_id:
        return
    try:
        is_first_turn = not st.session_state.get("sv_ai_history")
        add_message(chat_id, "user", prompt)
        add_message(chat_id, "assistant", answer)
        if is_first_turn:
            update_chat_title(chat_id, prompt.strip()[:60])
    except Exception as exc:  # Lỗi DB không được làm hỏng câu trả lời.
        print(f"[CHAT] Không lưu được lịch sử: {exc}")


def _sync_ai_history_with_chat() -> None:
    """Nạp lại lịch sử từ DB khi người dùng đổi hoặc tạo cuộc trò chuyện."""
    chat_id = st.session_state.get("current_chat_id")
    if not chat_id or st.session_state.get("_sv_ai_history_chat_id") == chat_id:
        return

    items: list[dict[str, Any]] = []
    try:
        for message in get_messages(chat_id):
            if message["role"] == "user":
                items.append({"question": message["content"], "answer": None})
            elif items:
                items[-1]["answer"] = message["content"]
    except Exception as exc:
        print(f"[CHAT] Không tải được lịch sử: {exc}")

    st.session_state["sv_ai_history"] = items
    st.session_state["_sv_ai_history_chat_id"] = chat_id


def _ask_existing_rag(prompt: str) -> dict[str, Any]:
    """Gọi RAG rồi lưu lượt hỏi-đáp vào lịch sử chat."""
    outcome = _run_rag(prompt)
    _persist_turn(prompt, outcome.get("answer", ""))
    return outcome


def _run_rag(prompt: str) -> dict[str, Any]:
    """Call the existing project's answer_question(retriever, vector_store, prompt)."""
    retriever, vector_store = _ensure_rag_resources()
    result = answer_question(retriever, vector_store, prompt)

    if not isinstance(result, dict):
        return {"answer": str(result)}

    if result.get("type") == "rag_answer":
        answer = str(result.get("answer") or "Chưa có nội dung trả lời.")
        source = result.get("source")
        if source:
            answer += f"\n\n---\n**Nguồn tư liệu:** {source}"
        return {"answer": answer, "sources": [source] if source else []}

    message = str(result.get("message") or "Chưa tìm thấy câu trả lời phù hợp.")
    videos = result.get("videos") or []
    if videos:
        lines = [message, "", "**Video tham khảo:**"]
        for video in videos:
            if not isinstance(video, dict):
                continue
            title = str(video.get("title") or "Video tham khảo")
            url = str(video.get("url") or "")
            if url.startswith(("https://", "http://")):
                lines.append(f"- [{title}]({url})")
            else:
                lines.append(f"- {title}")
        message = "\n".join(lines)
    return {"answer": message}


def _logout() -> None:
    """Clear session and return to app.py's authentication screen."""
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.rerun()


def _open_resource(path_value: str) -> str:
    """Index a local PDF under data/ using the project's retriever API."""
    path = Path(path_value).resolve()
    data_root = DATA_DIR.resolve()
    try:
        path.relative_to(data_root)
    except ValueError as exc:
        raise ValueError("Chỉ được xử lý tài liệu nằm bên trong thư mục data/.") from exc

    if not path.is_file():
        raise FileNotFoundError(f"Không tìm thấy tài liệu: {path.name}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(
            "Hiện tại chỉ hỗ trợ xử lý/index file PDF. "
            "Các loại file khác có thể được xem hoặc tải về nếu giao diện hỗ trợ."
        )

    # Kiểm tra theo nội dung file (lưu trên đĩa), không chỉ trong phiên:
    # nếu không, mỗi phiên mới sẽ index lại và tạo bản sao trong Chroma.
    file_hash = file_sha256(str(path))
    if is_file_indexed(file_hash):
        return f"Tài liệu {path.name} đã có trong kho truy xuất."

    documents = load_and_split_pdf(str(path), display_name=path.name)
    retriever, _ = _ensure_rag_resources()
    add_documents_to_retriever(retriever, documents)
    mark_file_indexed(file_hash, path.name)
    return f"Đã thêm {len(documents)} trang từ {path.name} vào kho truy xuất."


def _save_quiz_result(result: dict[str, Any]) -> None:
    """Save a UI practice result for the signed-in user."""
    user_id = _current_user_id()
    if not user_id:
        raise RuntimeError("Không tìm thấy user_id nên không thể lưu kết quả.")

    # Collection riêng: quiz_results dành cho từng câu của bài kiểm tra
    # (topic/is_correct); trộn hai schema sẽ làm sai thống kê chủ đề yếu.
    save_practice_result(user_id, result)


def _load_quiz_results(user_id: Any) -> list[dict[str, Any]]:
    if not user_id:
        return []
    return get_practice_results(user_id, limit=100)


def render_suviet_portal() -> None:
    """Render the portal; call only after app.py has authenticated the user."""
    st.session_state.setdefault("current_page", "home")
    page_key = str(st.session_state.get("current_page", "home"))
    valid_pages = {
        "home", "ai", "timeline", "library", "practice", "results", "admin", "event_detail"
    }
    if page_key not in valid_pages:
        page_key = "home"
        st.session_state["current_page"] = page_key

    if page_key == "admin" and _current_role() != "admin":
        page_key = "home"
        st.session_state["current_page"] = page_key

    if page_key == "ai":
        _sync_ai_history_with_chat()

    render_admin = None
    if _current_role() == "admin":
        try:
            from admin_ui import render_admin_page
            render_admin = render_admin_page
        except ImportError:
            render_admin = None

    render_suviet_page(
        page_key,
        on_navigate=set_suviet_page,
        on_submit_prompt=_ask_existing_rag,
        on_logout=_logout,
        on_submit_result=_save_quiz_result,
        load_results=_load_quiz_results,
        resource_roots=[str(DATA_DIR)],
        on_open_resource=_open_resource,
        render_admin=render_admin,
    )
