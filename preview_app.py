"""Chạy thử riêng các trang Sử Việt. Không thay app.py của dự án thật."""
import streamlit as st
from ui_router import render_suviet_page, set_suviet_page

st.set_page_config(page_title="Sử Việt — Bản xem thử giao diện", page_icon="📜", layout="wide")
st.session_state.setdefault("current_page", "home")
st.session_state.setdefault("user_name", "Người học")
st.session_state.setdefault("user_role", "student")

render_suviet_page(
    st.session_state.get("current_page", "home"),
    on_navigate=set_suviet_page,
    # Không truyền on_submit_prompt: demo không gọi AI/RAG thật.
)
