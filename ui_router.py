"""Router giao diện Sử Việt.

Đây là lớp giao diện; không thay thế auth, database, RAG hoặc admin logic hiện có.
Trong app.py, giữ nguyên điều kiện đăng nhập rồi gọi render_suviet_page(...)
cho trang người dùng đã đăng nhập.
"""
from __future__ import annotations

from typing import Any, Callable, Optional
import streamlit as st

from home_ui import render_home_page
from pages_ui import (
    render_ai_page,
    render_library_page,
    render_not_implemented_page,
    render_practice_page,
    render_results_page,
    render_timeline_page,
)


def set_suviet_page(page_key: str) -> None:
    """Router mặc định dùng session_state['current_page']; thay nếu app dùng tên khác."""
    # The event detail route is rendered by the timeline page's detail panel.
    if page_key == "event_detail":
        page_key = "timeline"
    st.session_state["current_page"] = page_key
    st.rerun()


def _ask_from_home(prompt: str, on_navigate: Optional[Callable[[str], None]]) -> None:
    """Đưa câu hỏi từ ô Home sang trang AI; không chạy RAG trực tiếp ở đây."""
    st.session_state["ai_prefill_prompt"] = prompt
    if on_navigate:
        on_navigate("ai")
    else:
        set_suviet_page("ai")


def render_suviet_page(
    page_key: str,
    *,
    on_navigate: Optional[Callable[[str], None]] = None,
    on_submit_prompt: Optional[Callable[[str], Any]] = None,
    on_logout: Optional[Callable[[], None]] = None,
    on_submit_result: Optional[Callable[[dict[str, Any]], Any]] = None,
    load_results: Optional[Callable[[Any], list[dict[str, Any]]]] = None,
    resource_roots: Optional[list[str]] = None,
    on_open_resource: Optional[Callable[[str], Any]] = None,
    render_admin: Optional[Callable[[], None]] = None,
) -> None:
    """Vẽ trang được chọn. Callback backend đều tùy chọn.

    Keys: home, ai, timeline, library, practice, results, admin.
    - on_submit_prompt(prompt): gọi pipeline RAG hiện tại và trả lời dạng str/dict.
    - load_results(user_id): trả về danh sách kết quả từ database.
    - on_submit_result(result): lưu một kết quả luyện tập vào database.
    - on_open_resource(path): mở hoặc đưa file qua quy trình xử lý tài liệu hiện tại.
    - render_admin(): gọi render_admin_page hiện có, không viết lại trang Admin.
    """
    nav = on_navigate or set_suviet_page

    if page_key == "home":
        render_home_page(
            on_navigate=nav,
            on_ask_ai=lambda prompt: _ask_from_home(prompt, on_navigate),
        )
    elif page_key == "ai":
        render_ai_page(on_navigate=nav, on_submit_prompt=on_submit_prompt, on_logout=on_logout)
    elif page_key == "timeline":
        render_timeline_page(on_navigate=nav, on_logout=on_logout)
    elif page_key == "library":
        render_library_page(
            on_navigate=nav,
            on_logout=on_logout,
            resource_roots=resource_roots,
            on_open_resource=on_open_resource,
        )
    elif page_key == "practice":
        render_practice_page(on_navigate=nav, on_logout=on_logout, on_submit_result=on_submit_result)
    elif page_key == "results":
        render_results_page(on_navigate=nav, on_logout=on_logout, load_results=load_results)
    elif page_key == "admin" and render_admin:
        if st.button("← Trở về trang người dùng", key="sv_admin_back_to_portal"):
            nav("home")
        render_admin()
    else:
        render_not_implemented_page(page_key, on_navigate=nav, on_logout=on_logout)
