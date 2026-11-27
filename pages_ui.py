"""Các trang con cho dự án Trợ lý học tập Lịch sử AI — Sử Việt."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional
import html

import streamlit as st


ROOT = Path(__file__).resolve().parent
ASSET_DIR = ROOT / "assets"
DATA_DIR = ROOT / "data"

COLORS = {
    "paper": "#F2E8D0",
    "brown": "#5C4033",
    "earth": "#A47551",
    "red": "#8B1A1A",
    "light": "#FBF5E8",
    "line": "#D8C4A6",
    "muted": "#806650",
    "green": "#66734B",
}

NAV_ITEMS = [
    ("⌂", "Tổng quan", "home"),
    ("◌", "Trợ lý AI", "ai"),
    ("◷", "Dòng thời gian", "timeline"),
    ("▤", "Thư viện tư liệu", "library"),
    ("▧", "Luyện tập", "practice"),
    ("▥", "Kết quả học tập", "results"),
]


# ============================================================
# CSS CHUNG
# ============================================================

def _inject_css() -> None:
    c = COLORS

    st.markdown(
        f"""
        <style>
          @import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&family=Libre+Baskerville:wght@400;700&display=swap');

          :root {{
            --sv-paper:{c['paper']};
            --sv-brown:{c['brown']};
            --sv-earth:{c['earth']};
            --sv-red:{c['red']};
            --sv-light:{c['light']};
            --sv-line:{c['line']};
            --sv-muted:{c['muted']};
          }}

          html,body,.stApp,[data-testid="stAppViewContainer"] {{
            background:var(--sv-paper);
            color:var(--sv-brown);
            font-family:'Be Vietnam Pro',Arial,sans-serif;
          }}

          [data-testid="stMainBlockContainer"],
          .stMainBlockContainer,
          section.main > div.block-container {{
            width:100%!important;
            max-width:none!important;
            padding:1.1rem clamp(1rem,2.1vw,2.35rem) 2.2rem!important;
          }}

          [data-testid="stHeader"] {{
            background:rgba(242,232,208,.96);
          }}

          section[data-testid="stSidebar"] {{
            width:17.5rem!important;
            min-width:17.5rem!important;
            max-width:17.5rem!important;
            background:linear-gradient(180deg,#F8F0E0 0%,#EFE0C5 100%);
            border-right:1px solid var(--sv-line);
          }}

          [data-testid="stSidebar"] > div {{
            padding-top:1rem;
          }}

          [data-testid="stSidebar"] .stButton button {{
            background:transparent;
            color:var(--sv-brown);
            border:1px solid transparent;
            text-align:left;
            border-radius:8px;
            min-height:42px;
            padding:.55rem .78rem;
            font:500 .88rem 'Be Vietnam Pro',Arial,sans-serif;
            box-shadow:none;
          }}

          [data-testid="stSidebar"] .stButton button:hover {{
            background:#E9D9BF;
            color:var(--sv-red);
            border-color:#E0CBAA;
          }}

          [data-testid="stSidebar"] .stButton button[kind="primary"] {{
            background:var(--sv-red);
            color:#FFF7E9;
            border-color:var(--sv-red);
          }}

          [data-testid="stSidebar"] .stButton button[kind="primary"]:hover {{
            background:#711414;
            color:#FFF7E9;
          }}

          .sv-brand {{
            text-align:center;
            padding:.4rem .2rem 1.05rem;
            border-bottom:1px solid var(--sv-line);
            margin-bottom:.85rem;
          }}

          .sv-emblem {{
            margin:0 auto .45rem;
            width:60px;
            height:60px;
            border:2px solid var(--sv-red);
            border-radius:50%;
            display:flex;
            align-items:center;
            justify-content:center;
            color:var(--sv-red);
            font-size:28px;
            font-family:Georgia,serif;
            box-shadow:
              inset 0 0 0 4px var(--sv-paper),
              inset 0 0 0 5px var(--sv-red);
          }}

          .sv-brand-name {{
            font:700 1.42rem 'Libre Baskerville',Georgia,serif;
            color:var(--sv-brown);
            letter-spacing:.04em;
          }}

          .sv-brand-sub {{
            font:.75rem 'Be Vietnam Pro',Arial,sans-serif;
            color:var(--sv-muted);
            margin-top:.32rem;
          }}

          .sv-page-kicker {{
            color:var(--sv-earth);
            font:600 .72rem 'Be Vietnam Pro',Arial,sans-serif;
            text-transform:uppercase;
            letter-spacing:.12em;
            margin-bottom:.42rem;
          }}

          .sv-page-title {{
            font:700 clamp(1.55rem,2.7vw,2.25rem)/1.2 'Libre Baskerville',Georgia,serif;
            color:var(--sv-brown);
            margin:0 0 .55rem;
          }}

          .sv-page-subtitle {{
            font:.92rem/1.7 'Be Vietnam Pro',Arial,sans-serif;
            color:var(--sv-muted);
            margin:0 0 1.15rem;
            max-width:900px;
          }}

          .sv-section-title {{
            font:700 1.12rem 'Libre Baskerville',Georgia,serif;
            color:var(--sv-brown);
            border-left:4px solid var(--sv-red);
            padding-left:.68rem;
            margin:.35rem 0 .85rem;
          }}

          .sv-panel {{
            background:rgba(255,250,240,.78);
            border:1px solid var(--sv-line);
            border-radius:10px;
            padding:1rem;
          }}

          [data-testid="stVerticalBlockBorderWrapper"] {{
            background:rgba(255,250,240,.58);
            border:1px solid var(--sv-line)!important;
            border-radius:10px!important;
          }}

          .sv-card-title {{
            font:700 1rem/1.4 'Libre Baskerville',Georgia,serif;
            color:var(--sv-brown);
            margin:.15rem 0 .35rem;
          }}

          .sv-date {{
            color:var(--sv-red);
            font:600 .75rem 'Be Vietnam Pro',Arial,sans-serif;
            margin-bottom:.35rem;
          }}

          .sv-muted {{
            color:var(--sv-muted);
            font:.81rem/1.65 'Be Vietnam Pro',Arial,sans-serif;
          }}

          .sv-chip {{
            display:inline-block;
            border:1px solid var(--sv-line);
            color:var(--sv-brown);
            border-radius:999px;
            padding:.18rem .55rem;
            font:.7rem 'Be Vietnam Pro',Arial,sans-serif;
            margin:.1rem .15rem .1rem 0;
          }}

          .sv-rule {{
            height:1px;
            background:var(--sv-line);
            margin:.85rem 0;
          }}

          .sv-topbar {{
            display:flex;
            justify-content:space-between;
            align-items:center;
            gap:.7rem;
            border-bottom:1px solid var(--sv-line);
            padding:.15rem 0 .7rem;
            margin-bottom:1.05rem;
            color:var(--sv-muted);
            font:.8rem 'Be Vietnam Pro',Arial,sans-serif;
          }}

          .sv-quote {{
            background:#EEE0C6;
            border-left:4px solid var(--sv-earth);
            padding:.75rem 1rem;
            border-radius:0 7px 7px 0;
            font:italic .9rem/1.6 Georgia,serif;
            color:var(--sv-brown);
          }}

          .sv-timeline-line {{
            border-top:2px solid var(--sv-earth);
            margin:.7rem 0;
          }}

          .stTextInput input,
          .stTextArea textarea,
          .stSelectbox div[data-baseweb="select"] > div {{
            background:var(--sv-light)!important;
            color:var(--sv-brown)!important;
            border-color:var(--sv-line)!important;
            border-radius:8px!important;
          }}

          .stTextInput input::placeholder,
          .stTextArea textarea::placeholder {{
            color:#92785E!important;
            opacity:1;
          }}

          .stButton button {{
            background:var(--sv-red);
            color:#FFF7E9;
            border:1px solid var(--sv-red);
            border-radius:8px;
            min-height:42px;
            font-family:'Be Vietnam Pro',Arial,sans-serif;
            font-weight:600;
          }}

          .stButton button:hover {{
            background:#711414;
            border-color:#711414;
            color:#FFF7E9;
          }}

          .stButton button[kind="secondary"] {{
            background:#F8F0E0;
            color:var(--sv-red);
            border-color:#CBAE8B;
          }}

          .stButton button[kind="secondary"]:hover {{
            background:#EBD9BE;
            color:var(--sv-red);
            border-color:var(--sv-earth);
          }}

          .stDownloadButton button {{
            background:var(--sv-earth);
            border-color:var(--sv-earth);
            color:#fff9ed;
          }}

          [data-testid="stRadio"] [role="radiogroup"] {{
            display:flex;
            flex-wrap:wrap;
            gap:.45rem .9rem;
          }}

          [data-testid="stRadio"] [role="radiogroup"] label,
          [data-testid="stRadio"] [role="radiogroup"] label *,
          [data-testid="stRadio"] [role="radiogroup"] label p {{
            color:var(--sv-brown)!important;
            font-family:'Be Vietnam Pro',Arial,sans-serif!important;
            font-size:.8rem!important;
            opacity:1!important;
          }}

          [data-testid="stRadio"] input {{
            accent-color:var(--sv-red)!important;
          }}

          [data-testid="stMetric"] {{
            background:#F8F0E0;
            border:1px solid var(--sv-line);
            border-radius:9px;
            padding:.72rem;
          }}

          [data-testid="stMetricLabel"] p {{
            color:var(--sv-muted)!important;
            font-family:'Be Vietnam Pro',Arial,sans-serif;
          }}

          [data-testid="stMetricValue"] {{
            color:var(--sv-brown)!important;
            font-family:'Libre Baskerville',Georgia,serif;
          }}

          [data-testid="stDataFrame"] {{
            border:1px solid var(--sv-line);
            border-radius:8px;
            overflow:hidden;
          }}

          [data-testid="stExpander"] {{
            border:1px solid var(--sv-line)!important;
            border-radius:8px!important;
            background:rgba(255,250,240,.45);
          }}

          .sv-resource-icon {{
            width:48px;
            height:58px;
            border-radius:4px 8px 8px 4px;
            background:#8B1A1A;
            color:#FBF5E8;
            display:flex;
            align-items:center;
            justify-content:center;
            font-size:1.5rem;
            box-shadow:inset 4px 0 rgba(255,255,255,.14);
          }}

          .sv-badge {{
            display:inline-block;
            border:1px solid #C7A16F;
            color:#7B4E25;
            background:#F4E4C7;
            padding:.3rem .6rem;
            border-radius:5px;
            font-size:.75rem;
          }}

          @media(max-width:850px) {{
            section[data-testid="stSidebar"] {{
              width:18rem!important;
              min-width:18rem!important;
            }}

            .sv-page-title {{
              font-size:1.55rem;
            }}

            .sv-panel {{
              padding:.75rem;
            }}
          }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _safe_text(value: Any) -> str:
    return html.escape(str(value if value is not None else ""))


def _render_sidebar(
    active_page: str,
    on_navigate: Optional[Callable[[str], None]] = None,
    on_logout: Optional[Callable[[], None]] = None,
) -> None:
    """Render brand/navigation only. app.py appends workspace actions below this menu."""

    with st.sidebar:
        st.markdown(
            """
            <div class="sv-brand">
                <div class="sv-emblem">☼</div>
                <div class="sv-brand-name">SỬ VIỆT</div>
                <div class="sv-brand-sub">Trợ lý học tập Lịch sử AI</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        for icon, label, key in NAV_ITEMS:
            if st.button(
                f"{icon}   {label}",
                key=f"sv_subnav_{active_page}_{key}",
                type="primary" if key == active_page else "secondary",
                use_container_width=True,
            ):
                _navigate(key, on_navigate)

        role = str(
            st.session_state.get(
                "user_role",
                st.session_state.get("role", ""),
            )
        ).lower()

        if role == "admin":
            if st.button(
                "⚙   Quản trị",
                key=f"sv_subnav_{active_page}_admin",
                type="primary" if active_page == "admin" else "secondary",
                use_container_width=True,
            ):
                _navigate("admin", on_navigate)


def _navigate(
    page_key: str,
    callback: Optional[Callable[[str], None]],
) -> None:
    if callback:
        callback(page_key)
    else:
        st.session_state["current_page"] = page_key
        st.rerun()


def _render_header(
    kicker: str,
    title: str,
    subtitle: str,
    active_page: str,
    on_navigate: Optional[Callable[[str], None]],
    on_logout: Optional[Callable[[], None]],
) -> None:
    _inject_css()
    _render_sidebar(active_page, on_navigate, on_logout)

    name = (
        st.session_state.get("user_name")
        or st.session_state.get("name")
        or st.session_state.get("user_email")
        or "Người học"
    )

    st.markdown(
        f"""
        <div class="sv-topbar">
            <span>📜　Không gian học tập lịch sử</span>
            <span>◉　{_safe_text(name)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        <div class="sv-page-kicker">{_safe_text(kicker)}</div>
        <h1 class="sv-page-title">{_safe_text(title)}</h1>
        <p class="sv-page-subtitle">{_safe_text(subtitle)}</p>
        """,
        unsafe_allow_html=True,
    )


# ============================================================
# DỮ LIỆU SỰ KIỆN LỊCH SỬ MẪU
# ============================================================

HISTORY_EVENTS = [
    {
        "period": "Dựng nước",
        "date": "Khoảng 1000 TCN – đầu Công nguyên",
        "year": -1000,
        "title": "Văn hóa Đông Sơn",
        "summary": "Di sản khảo cổ tiêu biểu của thời đại kim khí ở miền Bắc Việt Nam.",
        "detail": "Văn hóa Đông Sơn nổi bật với kỹ thuật đúc đồng, trống đồng và các hiện vật phản ánh đời sống xã hội cư dân Việt cổ.",
        "image": "dongson_drum.png",
        "tags": ["Văn hóa", "Khảo cổ"],
    },
    {
        "period": "Dựng nước",
        "date": "Năm 938",
        "year": 938,
        "title": "Chiến thắng Bạch Đằng",
        "summary": "Ngô Quyền đánh bại quân Nam Hán, tạo bước ngoặt lớn cho nền tự chủ.",
        "detail": "Ngô Quyền tận dụng địa hình sông Bạch Đằng và thủy triều để đánh bại quân Nam Hán năm 938.",
        "image": "thang_long.png",
        "tags": ["Quân sự", "Tự chủ"],
    },
    {
        "period": "Đại Việt",
        "date": "Năm 1010",
        "year": 1010,
        "title": "Dời đô ra Thăng Long",
        "summary": "Lý Công Uẩn ban Chiếu dời đô, chuyển kinh đô từ Hoa Lư ra Đại La.",
        "detail": "Năm 1010, Lý Công Uẩn quyết định dời đô ra Đại La và đổi tên thành Thăng Long. Sự kiện tạo cơ sở cho vị thế lâu dài của kinh đô.",
        "image": "thang_long.png",
        "tags": ["Nhà Lý", "Kinh đô"],
    },
    {
        "period": "Đại Việt",
        "date": "Năm 1288",
        "year": 1288,
        "title": "Chiến thắng Bạch Đằng thời Trần",
        "summary": "Quân dân nhà Trần đánh bại đạo quân Nguyên trong cuộc xâm lược lần thứ ba.",
        "detail": "Chiến thắng Bạch Đằng năm 1288 gắn với tài chỉ huy của Trần Hưng Đạo và nghệ thuật quân sự dựa vào địa hình sông nước.",
        "image": "historic_map.png",
        "tags": ["Nhà Trần", "Quân sự"],
    },
    {
        "period": "Đại Việt",
        "date": "1418–1427",
        "year": 1418,
        "title": "Khởi nghĩa Lam Sơn",
        "summary": "Phong trào do Lê Lợi lãnh đạo giành thắng lợi, kết thúc thời kỳ đô hộ của nhà Minh.",
        "detail": "Khởi nghĩa Lam Sơn phát triển từ căn cứ Thanh Hóa, nhận được sự tham gia rộng rãi và kết thúc bằng thắng lợi năm 1427.",
        "image": "historic_map.png",
        "tags": ["Nhà Lê", "Độc lập"],
    },
    {
        "period": "Tây Sơn",
        "date": "Năm 1785",
        "year": 1785,
        "title": "Rạch Gầm – Xoài Mút",
        "summary": "Quân Tây Sơn đánh bại lực lượng Xiêm trên sông Tiền.",
        "detail": "Trận Rạch Gầm – Xoài Mút là chiến thắng quan trọng của quân Tây Sơn trước lực lượng Xiêm năm 1785.",
        "image": "historic_map.png",
        "tags": ["Tây Sơn", "Quân sự"],
    },
    {
        "period": "Tây Sơn",
        "date": "Mùa xuân 1789",
        "year": 1789,
        "title": "Ngọc Hồi – Đống Đa",
        "summary": "Quang Trung chỉ huy quân Tây Sơn đánh bại quân Thanh.",
        "detail": "Cuộc tiến quân thần tốc của Quang Trung vào dịp Tết Kỷ Dậu 1789 dẫn tới thắng lợi trước quân Thanh ở Thăng Long và vùng phụ cận.",
        "image": "thang_long.png",
        "tags": ["Quang Trung", "Quân sự"],
    },
    {
        "period": "Cận – hiện đại",
        "date": "Năm 1858",
        "year": 1858,
        "title": "Pháp nổ súng xâm lược Việt Nam",
        "summary": "Liên quân Pháp – Tây Ban Nha tấn công Đà Nẵng.",
        "detail": "Cuộc tấn công Đà Nẵng năm 1858 đánh dấu giai đoạn mở đầu cuộc xâm lược của thực dân Pháp ở Việt Nam.",
        "image": "modern_vietnam.png",
        "tags": ["Cận đại", "Thuộc địa"],
    },
    {
        "period": "Cận – hiện đại",
        "date": "Tháng 8 năm 1945",
        "year": 1945,
        "title": "Cách mạng tháng Tám",
        "summary": "Nhân dân giành chính quyền tại nhiều địa phương, tạo bước ngoặt cho lịch sử hiện đại.",
        "detail": "Thắng lợi của Cách mạng tháng Tám năm 1945 mở đường cho sự ra đời của nước Việt Nam Dân chủ Cộng hòa.",
        "image": "modern_vietnam.png",
        "tags": ["Độc lập", "Hiện đại"],
    },
    {
        "period": "Cận – hiện đại",
        "date": "Ngày 2/9/1945",
        "year": 1945,
        "title": "Tuyên ngôn Độc lập",
        "summary": "Nước Việt Nam Dân chủ Cộng hòa ra đời tại Quảng trường Ba Đình.",
        "detail": "Ngày 2/9/1945, Chủ tịch Hồ Chí Minh đọc Tuyên ngôn Độc lập tại Ba Đình, tuyên bố sự ra đời của nước Việt Nam Dân chủ Cộng hòa.",
        "image": "modern_vietnam.png",
        "tags": ["Độc lập", "Hiện đại"],
    },
]


# ============================================================
# 1. TRỢ LÝ AI
# ============================================================

def render_ai_page(
    on_navigate: Optional[Callable[[str], None]] = None,
    on_submit_prompt: Optional[Callable[[str], Any]] = None,
    on_logout: Optional[Callable[[], None]] = None,
) -> None:

    _render_header(
        "HỎI ĐÁP VÀ KHÁM PHÁ",
        "Trợ lý AI lịch sử",
        "Hỏi bất kỳ điều gì về lịch sử Việt Nam. Câu trả lời nên dựa trên tư liệu tham khảo và nêu rõ nguồn khi có thể.",
        "ai",
        on_navigate,
        on_logout,
    )

    if "sv_ai_history" not in st.session_state:
        st.session_state["sv_ai_history"] = []

    pending = st.session_state.pop("ai_prefill_prompt", None)

    if pending is None:
        pending = st.session_state.pop("home_prompt_for_ai", None)

    if pending is not None:
        st.session_state["sv_ai_prompt"] = pending

    chat_col, side_col = st.columns([2.25, 1], gap="large")

    with chat_col:
        with st.container(border=True):
            st.markdown("#### 📜 Cuộc trò chuyện hiện tại")

            history = st.session_state["sv_ai_history"]

            if not history:
                st.markdown(
                    """
                    <div class="sv-quote">
                        Xin chào! Hãy hỏi về một sự kiện, nhân vật,
                        triều đại hoặc nguồn tư liệu lịch sử Việt Nam.
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                st.markdown("**Bạn có thể bắt đầu từ một câu hỏi gợi ý:**")

                suggestions = [
                    "Vì sao nhà Lý dời đô ra Thăng Long?",
                    "Điều gì làm nên chiến thắng Bạch Đằng năm 1288?",
                    "So sánh nhà Lý và nhà Trần.",
                ]

                s_cols = st.columns(3)

                for idx, (col, suggestion) in enumerate(zip(s_cols, suggestions)):
                    with col:
                        if st.button(
                            suggestion,
                            key=f"sv_ai_suggestion_{idx}",
                            use_container_width=True,
                        ):
                            st.session_state["sv_ai_prompt"] = suggestion
                            st.rerun()

            else:
                for item in history[-12:]:
                    st.markdown(
                        f"**Bạn hỏi**\n\n{item.get('question', '')}"
                    )

                    answer = item.get("answer")

                    if answer:
                        st.markdown("**Trợ lý AI**")
                        st.markdown(answer)

                    elif item.get("error"):
                        st.warning(item["error"])

                    st.markdown(
                        "<div class='sv-rule'></div>",
                        unsafe_allow_html=True,
                    )

        with st.form("sv_ai_prompt_form", clear_on_submit=True):
            prompt = st.text_area(
                "Câu hỏi",
                key="sv_ai_prompt",
                height=90,
                placeholder="Ví dụ: Vì sao chiến thắng Bạch Đằng năm 1288 có ý nghĩa quan trọng?",
                label_visibility="collapsed",
            )

            submitted = st.form_submit_button(
                "✧ Gửi câu hỏi cho trợ lý AI",
                use_container_width=True,
            )

        if submitted:
            query = (prompt or "").strip()

            if not query:
                st.warning("Bạn hãy nhập câu hỏi trước khi gửi.")

            elif not on_submit_prompt:
                st.session_state["sv_ai_history"].append({
                    "question": query,
                    "answer": None,
                    "error": "Chưa nối callback với pipeline RAG trong app.py. Câu hỏi chưa được gửi đến mô hình AI.",
                })

                st.warning(
                    "Giao diện đã nhận câu hỏi nhưng chưa kết nối backend AI. "
                    "Hãy nối on_submit_prompt với hàm RAG hiện có."
                )

            else:
                with st.spinner("Đang tìm thông tin và tạo câu trả lời..."):
                    try:
                        answer = on_submit_prompt(query)

                        if isinstance(answer, dict):
                            answer_text = (
                                answer.get("answer")
                                or answer.get("output")
                                or str(answer)
                            )
                            sources = answer.get("sources")

                        else:
                            answer_text = str(answer) if answer is not None else ""
                            sources = None

                        st.session_state["sv_ai_history"].append({
                            "question": query,
                            "answer": answer_text or "Pipeline đã chạy nhưng chưa trả về nội dung dạng văn bản.",
                            "sources": sources,
                        })

                    except Exception as exc:
                        st.session_state["sv_ai_history"].append({
                            "question": query,
                            "answer": None,
                            "error": f"Không thể lấy câu trả lời từ backend: {exc}",
                        })

                st.rerun()

        if st.button(
            "Xóa hiển thị hội thoại trong phiên này",
            key="sv_ai_clear_history",
        ):
            st.session_state["sv_ai_history"] = []
            st.caption(
                "Tin nhắn vẫn còn trong lịch sử tài khoản; "
                "bạn có thể chọn lại cuộc trò chuyện ở sidebar để tải lại."
            )
            st.rerun()

    with side_col:
        with st.container(border=True):
            st.markdown(
                """
                <div class="sv-card-title">Lịch sử hội thoại</div>
                <div class="sv-muted">
                    Các câu hỏi trong phiên làm việc hiện tại.
                </div>
                """,
                unsafe_allow_html=True,
            )

            history = st.session_state["sv_ai_history"]

            if history:
                for item in reversed(history[-6:]):
                    question = _safe_text(item.get("question", ""))[:100]

                    st.markdown(
                        f"""
                        <div class="sv-rule"></div>
                        <div style="font-weight:600;font-size:.82rem">
                            {question}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
            else:
                st.caption("Chưa có câu hỏi nào.")

        with st.container(border=True):
            st.markdown(
                """
                <div class="sv-card-title">Gợi ý sử dụng</div>
                <div class="sv-muted">
                    Hỏi rõ thời gian, nhân vật hoặc sự kiện.
                    Với câu hỏi học thuật, hãy kiểm tra phần nguồn tư liệu
                    và đối chiếu nhiều nguồn.
                </div>
                <div class="sv-rule"></div>
                <span class="sv-chip">Sự kiện</span>
                <span class="sv-chip">Nhân vật</span>
                <span class="sv-chip">Triều đại</span>
                <span class="sv-chip">Văn hóa</span>
                """,
                unsafe_allow_html=True,
            )


# ============================================================
# 2. DÒNG THỜI GIAN
# ============================================================

def render_timeline_page(
    on_navigate: Optional[Callable[[str], None]] = None,
    on_logout: Optional[Callable[[], None]] = None,
) -> None:

    _render_header(
        "DÒNG CHẢY LỊCH SỬ",
        "Dòng thời gian lịch sử Việt Nam",
        "Khám phá các dấu mốc theo thời kỳ, tìm hiểu bối cảnh và mở rộng câu chuyện bằng trợ lý AI.",
        "timeline",
        on_navigate,
        on_logout,
    )

    periods = [
        "Tất cả thời kỳ",
        "Dựng nước",
        "Đại Việt",
        "Tây Sơn",
        "Cận – hiện đại",
    ]

    f1, f2, f3 = st.columns([1.1, 1.1, 1.7])

    with f1:
        period = st.selectbox(
            "Thời kỳ",
            periods,
            key="sv_timeline_period",
        )

    with f2:
        tags = [
            "Tất cả chủ đề",
            "Văn hóa",
            "Quân sự",
            "Kinh đô",
            "Độc lập",
            "Hiện đại",
        ]

        tag = st.selectbox(
            "Chủ đề",
            tags,
            key="sv_timeline_tag",
        )

    with f3:
        query = st.text_input(
            "Tìm kiếm",
            key="sv_timeline_search",
            placeholder="Tìm sự kiện hoặc nhân vật...",
        )

    events = HISTORY_EVENTS

    if period != "Tất cả thời kỳ":
        events = [
            e for e in events
            if e["period"] == period
        ]

    if tag != "Tất cả chủ đề":
        events = [
            e for e in events
            if tag in e["tags"]
        ]

    if query.strip():
        needle = query.lower().strip()

        events = [
            e for e in events
            if needle in (
                e["title"]
                + " "
                + e["summary"]
                + " "
                + e["date"]
            ).lower()
        ]

    with st.container(border=True):
        st.markdown(
            """
            <div class="sv-card-title">Dòng chảy qua các thời kỳ</div>
            <div class="sv-timeline-line"></div>
            """,
            unsafe_allow_html=True,
        )

        tcols = st.columns(4)

        period_info = [
            ("Dựng nước", "2879 TCN – 938"),
            ("Đại Việt", "938 – 1527"),
            ("Tây Sơn", "1771 – 1802"),
            ("Cận – hiện đại", "1858 – nay"),
        ]

        for col, (name, years) in zip(tcols, period_info):
            with col:
                color = COLORS["red"] if period == name else COLORS["brown"]

                st.markdown(
                    f"""
                    <div style="text-align:center;color:{color};font-weight:600">
                        ●<br>
                        {_safe_text(name)}<br>
                        <span style="
                            font-size:.72rem;
                            font-weight:400;
                            color:{COLORS['muted']}
                        ">
                            {_safe_text(years)}
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    st.markdown(
        f"""
        <div class="sv-section-title">
            Sự kiện tiêu biểu · {len(events)} kết quả
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not events:
        st.info(
            "Không tìm thấy sự kiện phù hợp. "
            "Hãy thử từ khóa hoặc bộ lọc khác."
        )

    for event in sorted(events, key=lambda item: item["year"]):
        with st.container(border=True):
            image_col, copy_col, action_col = st.columns(
                [1, 3.1, 1.05],
                gap="medium",
            )

            with image_col:
                image_path = ASSET_DIR / event["image"]

                if image_path.exists():
                    st.image(
                        str(image_path),
                        use_container_width=True,
                    )

            with copy_col:
                st.markdown(
                    f"""
                    <div class="sv-date">
                        {_safe_text(event['date'])}
                        · {_safe_text(event['period'])}
                    </div>
                    <div class="sv-card-title">
                        {_safe_text(event['title'])}
                    </div>
                    <div class="sv-muted">
                        {_safe_text(event['summary'])}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                st.markdown(
                    "".join(
                        f"<span class='sv-chip'>{_safe_text(t)}</span>"
                        for t in event["tags"]
                    ),
                    unsafe_allow_html=True,
                )

            with action_col:
                if st.button(
                    "Xem chi tiết",
                    key=f"sv_event_detail_{event['year']}_{event['title']}",
                    use_container_width=True,
                ):
                    st.session_state["sv_selected_event"] = event

                if st.button(
                    "Hỏi AI",
                    key=f"sv_event_ask_{event['year']}_{event['title']}",
                    use_container_width=True,
                ):
                    st.session_state["ai_prefill_prompt"] = (
                        f"Hãy giải thích bối cảnh, diễn biến và ý nghĩa "
                        f"của sự kiện: {event['title']} ({event['date']})."
                    )

                    _navigate("ai", on_navigate)

    chosen = st.session_state.get("sv_selected_event")

    if chosen:
        st.markdown(
            '<div class="sv-section-title">Chi tiết sự kiện đã chọn</div>',
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            st.markdown(
                f"""
                <div class="sv-date">{_safe_text(chosen['date'])}</div>
                <div class="sv-page-title" style="font-size:1.4rem">
                    {_safe_text(chosen['title'])}
                </div>
                <p class="sv-muted">{_safe_text(chosen['detail'])}</p>
                """,
                unsafe_allow_html=True,
            )

            left, right = st.columns([1, 4])

            with left:
                if st.button(
                    "Hỏi AI về sự kiện",
                    key="sv_detail_ask_ai",
                ):
                    st.session_state["ai_prefill_prompt"] = (
                        f"Giải thích sâu hơn về {chosen['title']} "
                        f"({chosen['date']}), nêu nguồn tham khảo nếu có."
                    )
                    _navigate("ai", on_navigate)

            with right:
                if st.button(
                    "Đóng chi tiết",
                    key="sv_close_event_detail",
                ):
                    st.session_state.pop("sv_selected_event", None)
                    st.rerun()


# ============================================================
# 3. THƯ VIỆN TƯ LIỆU
# ============================================================

def _find_resources() -> list[dict[str, Any]]:
    resources: list[dict[str, Any]] = []

    if not DATA_DIR.exists():
        return resources

    allowed = {
        ".pdf",
        ".md",
        ".txt",
        ".docx",
        ".pptx",
    }

    try:
        paths = sorted(
            p for p in DATA_DIR.rglob("*")
            if p.is_file() and p.suffix.lower() in allowed
        )
    except OSError:
        return resources

    for path in paths:
        try:
            relative = path.relative_to(ROOT)
            size = path.stat().st_size
        except (OSError, ValueError):
            relative, size = path.name, 0

        ext = path.suffix.lower()

        type_label = {
            ".pdf": "PDF",
            ".md": "Markdown",
            ".txt": "Văn bản",
            ".docx": "Word",
            ".pptx": "PowerPoint",
        }.get(ext, ext.upper())

        resources.append({
            "name": path.stem.replace("_", " ").replace("-", " "),
            "filename": path.name,
            "path": str(path),
            "relative": str(relative),
            "type": type_label,
            "size": size,
        })

    return resources


def render_library_page(
    on_navigate: Optional[Callable[[str], None]] = None,
    on_logout: Optional[Callable[[], None]] = None,
    resource_roots: Optional[list[str | Path]] = None,
    on_open_resource: Optional[Callable[[str], Any]] = None,
) -> None:

    _render_header(
        "KHO TƯ LIỆU",
        "Thư viện tư liệu lịch sử",
        "Tìm kiếm và khám phá tài liệu học tập, nguồn đọc và tư liệu lịch sử được lưu trong dự án.",
        "library",
        on_navigate,
        on_logout,
    )

    resources = _find_resources()

    if resource_roots:
        resources = []

        allowed = {
            ".pdf",
            ".md",
            ".txt",
            ".docx",
            ".pptx",
        }

        for root in resource_roots:
            base = Path(root)

            if base.exists():
                for path in sorted(
                    p for p in base.rglob("*")
                    if p.is_file() and p.suffix.lower() in allowed
                ):
                    size = path.stat().st_size

                    type_label = {
                        ".pdf": "PDF",
                        ".md": "Markdown",
                        ".txt": "Văn bản",
                        ".docx": "Word",
                        ".pptx": "PowerPoint",
                    }.get(path.suffix.lower(), path.suffix.upper())

                    resources.append({
                        "name": path.stem.replace("_", " ").replace("-", " "),
                        "filename": path.name,
                        "path": str(path),
                        "relative": str(path),
                        "type": type_label,
                        "size": size,
                    })

    c1, c2, c3 = st.columns([2.3, 1, 1])

    with c1:
        query = st.text_input(
            "Tìm tài liệu",
            key="sv_library_search",
            placeholder="Tên tài liệu, chủ đề hoặc từ khóa...",
        )

    with c2:
        types = ["Tất cả loại"] + sorted({
            r["type"] for r in resources
        })

        type_filter = st.selectbox(
            "Loại tài liệu",
            types,
            key="sv_library_type",
        )

    with c3:
        st.markdown(
            "<div style='height:1.7rem'></div>",
            unsafe_allow_html=True,
        )
        st.metric("Tài liệu trong thư mục", len(resources))

    filtered = resources

    if query.strip():
        q = query.lower().strip()

        filtered = [
            r for r in filtered
            if q in (
                r["name"]
                + " "
                + r["filename"]
                + " "
                + r["relative"]
            ).lower()
        ]

    if type_filter != "Tất cả loại":
        filtered = [
            r for r in filtered
            if r["type"] == type_filter
        ]

    st.markdown(
        '<div class="sv-section-title">Bộ sưu tập của bạn</div>',
        unsafe_allow_html=True,
    )

    if not filtered:
        st.info(
            "Chưa tìm thấy tài liệu trong thư mục data/. "
            "Hãy kiểm tra vị trí lưu PDF hoặc truyền resource_roots khi tích hợp."
        )

        st.markdown(
            """
            <div class="sv-quote">
                Trang này đang liệt kê tài liệu có sẵn trong thư mục dữ liệu
                cục bộ, chưa tự đọc nội dung hay đưa file mới vào kho vector RAG.
            </div>
            """,
            unsafe_allow_html=True,
        )

    else:
        cols = st.columns(3, gap="medium")

        for i, res in enumerate(filtered):
            with cols[i % 3]:
                with st.container(border=True):
                    st.markdown(
                        f"""
                        <div class="sv-resource-icon">▤</div>
                        <div class="sv-date" style="margin-top:.65rem">
                            {_safe_text(res['type'])}
                            · {res['size']/1024:.0f} KB
                        </div>
                        <div class="sv-card-title">
                            {_safe_text(res['name'])}
                        </div>
                        <div class="sv-muted" style="word-break:break-word">
                            {_safe_text(res['filename'])}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    if st.button(
                        "Mở / xử lý",
                        key=f"sv_library_open_{i}_{res['filename']}",
                        use_container_width=True,
                    ):
                        if on_open_resource:
                            try:
                                response = on_open_resource(res["path"])

                                if response is not None:
                                    st.info(str(response))

                            except Exception as exc:
                                st.error(f"Không thể mở tài liệu: {exc}")

                        else:
                            st.session_state["sv_selected_resource"] = res

                            st.info(
                                "Đã chọn tài liệu. Hãy nối on_open_resource "
                                "với trình đọc PDF hoặc quy trình RAG hiện tại "
                                "để xử lý nội dung."
                            )

                    if Path(res["path"]).suffix.lower() in {
                        ".pdf",
                        ".txt",
                        ".md",
                    }:
                        try:
                            with open(res["path"], "rb") as file:
                                file_bytes = file.read()

                            st.download_button(
                                "Tải xuống",
                                data=file_bytes,
                                file_name=res["filename"],
                                key=f"sv_library_download_{i}_{res['filename']}",
                                use_container_width=True,
                            )

                        except OSError:
                            st.caption(
                                "Không thể tải file từ vị trí hiện tại."
                            )

    st.markdown(
        """
        <div class="sv-section-title">
            Cách dùng tư liệu cùng trợ lý AI
        </div>
        <div class="sv-panel">
            <div class="sv-muted">
                Chọn tài liệu trong thư viện rồi nối nó với chức năng
                đọc PDF / truy xuất ngữ cảnh của dự án. Không phải tài liệu
                nào được liệt kê ở đây cũng đã được lập chỉ mục trong vector store.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button(
        "Đặt câu hỏi về lịch sử với AI",
        key="sv_library_to_ai",
    ):
        st.session_state["ai_prefill_prompt"] = (
            "Hãy giúp tôi tìm hiểu một chủ đề lịch sử Việt Nam "
            "và nêu nguồn tham khảo."
        )
        _navigate("ai", on_navigate)


# ============================================================
# 4. LUYỆN TẬP
# ============================================================

QUIZ_QUESTIONS = [
    {
        "question": "Chiếu dời đô của Lý Công Uẩn được ban hành năm nào?",
        "choices": ["1009", "1010", "1011", "1020"],
        "answer": 1,
        "explanation": "Năm 1010, Lý Công Uẩn quyết định dời đô từ Hoa Lư ra Đại La và đổi tên thành Thăng Long.",
    },
    {
        "question": "Chiến thắng Bạch Đằng năm 938 gắn với nhân vật nào?",
        "choices": ["Trần Hưng Đạo", "Lê Lợi", "Ngô Quyền", "Quang Trung"],
        "answer": 2,
        "explanation": "Ngô Quyền lãnh đạo chiến thắng Bạch Đằng năm 938 trước quân Nam Hán.",
    },
    {
        "question": "Chiến thắng Bạch Đằng năm 1288 diễn ra dưới triều đại nào?",
        "choices": ["Nhà Lý", "Nhà Trần", "Nhà Lê sơ", "Tây Sơn"],
        "answer": 1,
        "explanation": "Chiến thắng năm 1288 diễn ra dưới triều Trần, trong cuộc kháng chiến chống Nguyên – Mông lần thứ ba.",
    },
    {
        "question": "Chiến thắng Ngọc Hồi – Đống Đa gắn với năm nào?",
        "choices": ["1785", "1788", "1789", "1802"],
        "answer": 2,
        "explanation": "Quang Trung chỉ huy quân Tây Sơn đánh bại quân Thanh vào mùa xuân năm 1789.",
    },
    {
        "question": "Tuyên ngôn Độc lập được đọc tại Ba Đình vào ngày nào?",
        "choices": ["19/8/1945", "2/9/1945", "7/5/1954", "30/4/1975"],
        "answer": 1,
        "explanation": "Ngày 2/9/1945, Tuyên ngôn Độc lập được đọc tại Quảng trường Ba Đình.",
    },
]


def render_practice_page(
    on_navigate: Optional[Callable[[str], None]] = None,
    on_logout: Optional[Callable[[], None]] = None,
    on_submit_result: Optional[Callable[[dict[str, Any]], Any]] = None,
) -> None:

    _render_header(
        "ÔN TẬP VÀ CỦNG CỐ",
        "Luyện tập kiến thức lịch sử",
        "Kiểm tra kiến thức qua câu hỏi trắc nghiệm. Bộ câu hỏi hiện tại là mẫu để thử giao diện; có thể thay bằng ngân hàng câu hỏi của dự án.",
        "practice",
        on_navigate,
        on_logout,
    )

    if st.session_state.get("sv_quiz_complete"):
        score = int(st.session_state.get("sv_quiz_score", 0))
        total = len(QUIZ_QUESTIONS)

        with st.container(border=True):
            st.success(
                f"Bạn đã hoàn thành bài luyện tập: "
                f"{score}/{total} câu đúng ({round(score/total*100)}%)."
            )

            m1, m2, m3 = st.columns(3)

            m1.metric("Số câu đúng", f"{score}/{total}")
            m2.metric("Độ chính xác", f"{round(score/total*100)}%")
            m3.metric("Câu đã làm", total)

        if st.button(
            "Làm lại bài luyện tập",
            key="sv_quiz_restart",
        ):
            for key in [
                "sv_quiz_index",
                "sv_quiz_answers",
                "sv_quiz_checked",
                "sv_quiz_feedback",
                "sv_quiz_complete",
                "sv_quiz_score",
            ]:
                st.session_state.pop(key, None)

            st.rerun()

        if st.button(
            "Xem kết quả học tập",
            key="sv_quiz_go_results",
        ):
            _navigate("results", on_navigate)

        return

    st.session_state.setdefault("sv_quiz_index", 0)
    st.session_state.setdefault("sv_quiz_answers", {})
    st.session_state.setdefault("sv_quiz_checked", {})

    idx = min(
        int(st.session_state["sv_quiz_index"]),
        len(QUIZ_QUESTIONS) - 1,
    )

    question = QUIZ_QUESTIONS[idx]

    answers: dict[int, int] = st.session_state["sv_quiz_answers"]
    checked: dict[int, bool] = st.session_state["sv_quiz_checked"]

    score_so_far = sum(
        1 for i, a in answers.items()
        if a == QUIZ_QUESTIONS[i]["answer"]
    )

    main, side = st.columns([2.1, 1], gap="large")

    with main:
        st.markdown(
            f"""
            <div class="sv-date">
                CÂU HỎI {idx+1} / {len(QUIZ_QUESTIONS)}
            </div>
            <div class="sv-section-title">
                {_safe_text(question['question'])}
            </div>
            """,
            unsafe_allow_html=True,
        )

        selected = st.radio(
            "Lựa chọn đáp án",
            question["choices"],
            index=answers.get(idx),
            key=f"sv_quiz_choice_{idx}",
            label_visibility="collapsed",
        )

        selected_idx = question["choices"].index(selected)

        btn1, btn2 = st.columns([1, 1])

        with btn1:
            check_clicked = st.button(
                "Kiểm tra đáp án",
                key=f"sv_quiz_check_{idx}",
                use_container_width=True,
            )

        with btn2:
            next_clicked = st.button(
                "Câu tiếp theo →"
                if idx < len(QUIZ_QUESTIONS) - 1
                else "Hoàn thành bài",
                key=f"sv_quiz_next_{idx}",
                disabled=not checked.get(idx, False),
                use_container_width=True,
            )

        if check_clicked:
            answers[idx] = selected_idx
            checked[idx] = True

            st.session_state["sv_quiz_answers"] = answers
            st.session_state["sv_quiz_checked"] = checked
            st.session_state["sv_quiz_feedback"] = (
                selected_idx == question["answer"]
            )

            st.rerun()

        if checked.get(idx, False):
            is_correct = answers.get(idx) == question["answer"]

            if is_correct:
                st.success(
                    "Chính xác! " + question["explanation"]
                )
            else:
                st.error(
                    f"Chưa chính xác. Đáp án đúng: "
                    f"{question['choices'][question['answer']]}. "
                    + question["explanation"]
                )

        if next_clicked:
            if idx < len(QUIZ_QUESTIONS) - 1:
                st.session_state["sv_quiz_index"] = idx + 1
                st.rerun()

            else:
                score = sum(
                    1 for i, a in answers.items()
                    if a == QUIZ_QUESTIONS[i]["answer"]
                )

                result = {
                    "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "score": score,
                    "total": len(QUIZ_QUESTIONS),
                    "accuracy": round(
                        score / len(QUIZ_QUESTIONS) * 100
                    ),
                    "source": "sample_quiz",
                }

                results = st.session_state.setdefault(
                    "sv_practice_results",
                    [],
                )

                results.append(result)

                st.session_state["sv_quiz_score"] = score
                st.session_state["sv_quiz_complete"] = True

                if on_submit_result:
                    try:
                        on_submit_result(result)
                    except Exception as exc:
                        st.warning(
                            f"Bài đã hoàn thành nhưng chưa lưu được "
                            f"vào hệ thống: {exc}"
                        )

                st.rerun()

    with side:
        with st.container(border=True):
            st.markdown(
                '<div class="sv-card-title">Tiến độ bài làm</div>',
                unsafe_allow_html=True,
            )

            st.progress(
                (idx + (1 if checked.get(idx, False) else 0))
                / len(QUIZ_QUESTIONS)
            )

            st.markdown(
                f"**{idx+1}/{len(QUIZ_QUESTIONS)} câu** đã mở"
            )

            st.markdown(
                f"**{score_so_far} câu đúng** trong các câu đã chấm"
            )

            st.markdown(
                """
                <div class="sv-rule"></div>
                <div class="sv-muted">
                    Mẹo ôn tập: đọc kỹ mốc thời gian, tên nhân vật
                    và bối cảnh trước khi chọn đáp án.
                </div>
                """,
                unsafe_allow_html=True,
            )

        with st.container(border=True):
            st.markdown(
                """
                <div class="sv-card-title">Huy hiệu học tập</div>
                <div class="sv-muted">
                    Huy hiệu và điểm tích lũy thực tế cần được nối
                    với dữ liệu người dùng trong database.
                </div>
                <div style="font-size:1.8rem;margin-top:.7rem">
                    🏅 📜 🏛️
                </div>
                """,
                unsafe_allow_html=True,
            )


# ============================================================
# 5. KẾT QUẢ HỌC TẬP
# ============================================================

def render_results_page(
    on_navigate: Optional[Callable[[str], None]] = None,
    on_logout: Optional[Callable[[], None]] = None,
    load_results: Optional[Callable[[Any], list[dict[str, Any]]]] = None,
) -> None:

    _render_header(
        "THEO DÕI TIẾN ĐỘ",
        "Kết quả học tập",
        "Theo dõi tiến độ và xem lại kết quả làm bài. Số liệu phiên hiện tại chỉ tồn tại trong session nếu chưa nối database.",
        "results",
        on_navigate,
        on_logout,
    )

    user_id = st.session_state.get("user_id")

    results: list[dict[str, Any]] = []
    source_label = "Phiên hiện tại"

    if load_results:
        try:
            loaded = load_results(user_id)

            if loaded:
                results = list(loaded)
                source_label = "Database"

        except Exception as exc:
            st.warning(
                f"Không tải được kết quả từ database: {exc}"
            )

    if not results:
        results = list(
            st.session_state.get("sv_practice_results", [])
        )

    accuracy_values = []

    for r in results:
        try:
            if "accuracy" in r:
                accuracy_values.append(float(r["accuracy"]))

            elif r.get("total"):
                accuracy_values.append(
                    float(r.get("score", 0))
                    / float(r["total"])
                    * 100
                )

        except (TypeError, ValueError, ZeroDivisionError):
            continue

    total_attempts = len(results)

    avg_accuracy = (
        round(sum(accuracy_values) / len(accuracy_values))
        if accuracy_values else 0
    )

    best_accuracy = (
        round(max(accuracy_values))
        if accuracy_values else 0
    )

    total_questions = sum(
        int(r.get("total", 0) or 0)
        for r in results
    )

    m1, m2, m3, m4 = st.columns(4)

    m1.metric("Lượt luyện tập", total_attempts)
    m2.metric("Độ chính xác trung bình", f"{avg_accuracy}%")
    m3.metric("Thành tích tốt nhất", f"{best_accuracy}%")
    m4.metric("Số câu đã làm", total_questions)

    left, right = st.columns([1.4, 1], gap="large")

    with left:
        with st.container(border=True):
            st.markdown(
                '<div class="sv-card-title">Biểu đồ tiến độ</div>',
                unsafe_allow_html=True,
            )

            if results and accuracy_values:
                chart_rows = []

                for idx, r in enumerate(results):
                    acc = r.get("accuracy")

                    if acc is None and r.get("total"):
                        acc = round(
                            float(r.get("score", 0))
                            / float(r.get("total", 1))
                            * 100
                        )

                    chart_rows.append({
                        "Lần luyện tập": idx + 1,
                        "Độ chính xác (%)": float(acc or 0),
                    })

                chart_df = (
                    __import__("pandas")
                    .DataFrame(chart_rows)
                    .set_index("Lần luyện tập")
                )

                st.line_chart(
                    chart_df,
                    use_container_width=True,
                )

            else:
                st.info(
                    "Chưa có kết quả. Hãy hoàn thành một bài "
                    "luyện tập để xem biểu đồ tiến độ."
                )

            st.caption(f"Nguồn dữ liệu: {source_label}")

    with right:
        with st.container(border=True):
            st.markdown(
                """
                <div class="sv-card-title">Mục tiêu gợi ý</div>
                <div class="sv-muted">
                    Đây là mục tiêu tham khảo để hỗ trợ việc học,
                    không phải dữ liệu đánh giá chính thức.
                </div>
                """,
                unsafe_allow_html=True,
            )

            st.progress(min(avg_accuracy / 100, 1.0))

            st.write(
                f"Mốc độ chính xác 80% · hiện tại {avg_accuracy}%"
            )

            st.markdown(
                """
                <div class="sv-rule"></div>
                <div class="sv-card-title">Huy hiệu</div>
                <div class="sv-muted">
                    Huy hiệu sẽ hiển thị theo thành tích khi được
                    kết nối với cơ chế điểm thưởng của ứng dụng.
                </div>
                <div style="font-size:1.75rem;margin-top:.5rem">
                    🏅　📜　🏛️
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown(
        '<div class="sv-section-title">Lịch sử các lần luyện tập</div>',
        unsafe_allow_html=True,
    )

    if results:
        table_rows = []

        for idx, r in enumerate(reversed(results), 1):
            score = r.get("score", 0)
            total = r.get("total", 0)
            accuracy = r.get("accuracy")

            if accuracy is None and total:
                accuracy = round(
                    float(score) / float(total) * 100
                )

            table_rows.append({
                "Lần gần đây": idx,
                "Thời gian": r.get("date", "—"),
                "Điểm": f"{score}/{total}",
                "Độ chính xác": f"{accuracy or 0}%",
            })

        st.dataframe(
            table_rows,
            use_container_width=True,
            hide_index=True,
        )

    else:
        st.info(
            "Chưa có dữ liệu kết quả trong phiên này. "
            "Hãy làm bài luyện tập hoặc kết nối load_results với database của dự án."
        )


# ============================================================
# TRANG DỰ PHÒNG
# ============================================================

def render_not_implemented_page(
    page_key: str,
    on_navigate: Optional[Callable[[str], None]] = None,
    on_logout: Optional[Callable[[], None]] = None,
) -> None:

    labels = {
        "admin": "Quản trị",
        "event_detail": "Chi tiết sự kiện",
    }

    label = labels.get(
        page_key,
        page_key.replace("_", " ").title(),
    )

    _render_header(
        "SỬ VIỆT",
        label,
        "Trang này được quản lý bởi phần điều hướng hiện có của ứng dụng.",
        page_key,
        on_navigate,
        on_logout,
    )

    st.info(
        "Hãy nối trang này với bộ định tuyến/backend hiện có trong app.py."
    )

    if st.button(
        "Về trang chủ",
        key=f"sv_fallback_home_{page_key}",
    ):
        _navigate("home", on_navigate)