"""Trang chủ Sử Việt - giao diện Streamlit.

Tích hợp:
    from home_ui import render_home_page
    render_home_page(on_navigate=your_navigation_callback,
                     on_ask_ai=your_ai_callback)

Callbacks:
    on_navigate(page_key): chuyển đến trang tương ứng.
    on_ask_ai(prompt): gửi câu hỏi sang trợ lý AI.
"""
from __future__ import annotations

import base64
import html
from pathlib import Path
from typing import Callable, Optional

import streamlit as st


ASSET_DIR = Path(__file__).resolve().parent / "assets"

COLORS = {
    "paper": "#F2E8D0",
    "brown": "#5C4033",
    "earth": "#A47551",
    "red": "#8B1A1A",
    "paper_light": "#FBF5E8",
    "line": "#D8C4A6",
    "muted": "#806650",
}


PERIODS = {
    "Dựng nước": {
        "years": "2879 TCN – 938",
        "events": [
            {
                "title": "Văn hóa Đông Sơn",
                "date": "Khoảng 1000 TCN – đầu Công nguyên",
                "description": "Không gian văn hóa tiêu biểu của thời đại kim khí ở miền Bắc Việt Nam.",
                "image": "dongson_drum.png",
            },
            {
                "title": "Văn Lang – Âu Lạc",
                "date": "Thời kỳ dựng nước theo truyền thống",
                "description": "Những câu chuyện khởi đầu về cộng đồng cư dân và nhà nước sơ khai của người Việt.",
                "image": "thang_long.png",
            },
            {
                "title": "Trống đồng Đông Sơn",
                "date": "Thời đại kim khí",
                "description": "Di vật phản ánh kỹ thuật đúc đồng và đời sống văn hóa của cư dân Việt cổ.",
                "image": "dongson_drum.png",
            },
            {
                "title": "Chiến thắng Bạch Đằng",
                "date": "Năm 938",
                "description": "Ngô Quyền đánh bại quân Nam Hán, mở ra bước ngoặt lớn cho nền tự chủ.",
                "image": "thang_long.png",
            },
        ],
    },
    "Đại Việt": {
        "years": "938 – 1527",
        "events": [
            {
                "title": "Dời đô ra Thăng Long",
                "date": "Năm 1010",
                "description": "Lý Công Uẩn ban Chiếu dời đô, mở ra thời kỳ phát triển mới của kinh đô.",
                "image": "thang_long.png",
            },
            {
                "title": "Chiến thắng Bạch Đằng",
                "date": "Năm 1288",
                "description": "Quân dân nhà Trần đánh bại cuộc xâm lược của quân Nguyên – Mông.",
                "image": "historic_map.png",
            },
            {
                "title": "Khởi nghĩa Lam Sơn",
                "date": "1418 – 1427",
                "description": "Phong trào do Lê Lợi lãnh đạo giành thắng lợi, kết thúc ách đô hộ của nhà Minh.",
                "image": "thang_long.png",
            },
            {
                "title": "Đại Việt thời Lê sơ",
                "date": "Thế kỷ XV",
                "description": "Nhà nước được củng cố, văn hóa, giáo dục và luật pháp phát triển.",
                "image": "historic_map.png",
            },
        ],
    },
    "Tây Sơn": {
        "years": "1771 – 1802",
        "events": [
            {
                "title": "Phong trào Tây Sơn",
                "date": "Từ năm 1771",
                "description": "Phong trào làm thay đổi cục diện chính trị ở Đàng Trong và Đàng Ngoài.",
                "image": "thang_long.png",
            },
            {
                "title": "Chiến thắng Rạch Gầm – Xoài Mút",
                "date": "Năm 1785",
                "description": "Quân Tây Sơn đánh bại lực lượng Xiêm trên sông Tiền.",
                "image": "historic_map.png",
            },
            {
                "title": "Ngọc Hồi – Đống Đa",
                "date": "Mùa xuân năm 1789",
                "description": "Quang Trung chỉ huy quân Tây Sơn đánh bại quân Thanh.",
                "image": "thang_long.png",
            },
            {
                "title": "Triều đại Tây Sơn",
                "date": "Cuối thế kỷ XVIII",
                "description": "Một giai đoạn nhiều biến động với những cải cách và chiến dịch quân sự lớn.",
                "image": "historic_map.png",
            },
        ],
    },
    "Cận – hiện đại": {
        "years": "1858 – nay",
        "events": [
            {
                "title": "Pháp nổ súng xâm lược",
                "date": "Năm 1858",
                "description": "Liên quân Pháp – Tây Ban Nha tấn công Đà Nẵng, mở đầu cuộc xâm lược Việt Nam.",
                "image": "modern_vietnam.png",
            },
            {
                "title": "Phong trào giành độc lập",
                "date": "Cuối thế kỷ XIX – đầu thế kỷ XX",
                "description": "Nhiều phong trào yêu nước xuất hiện, tìm kiếm con đường giải phóng dân tộc.",
                "image": "historic_map.png",
            },
            {
                "title": "Cách mạng tháng Tám",
                "date": "Tháng 8 năm 1945",
                "description": "Nhân dân giành chính quyền, tạo bước ngoặt quyết định cho lịch sử hiện đại.",
                "image": "modern_vietnam.png",
            },
            {
                "title": "Tuyên ngôn Độc lập",
                "date": "Ngày 2/9/1945",
                "description": "Nước Việt Nam Dân chủ Cộng hòa ra đời tại Quảng trường Ba Đình.",
                "image": "modern_vietnam.png",
            },
        ],
    },
}


def _image_data(filename: str) -> str:
    """Đọc ảnh cục bộ và chuyển thành data URI."""
    path = ASSET_DIR / filename

    if not path.exists():
        return ""

    suffix = path.suffix.lower()
    mime = "image/jpeg" if suffix in {".jpg", ".jpeg"} else "image/png"

    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _css(hero_uri: str) -> str:
    c = COLORS

    return f"""
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&family=Libre+Baskerville:wght@400;700&display=swap');

      :root {{
        --sv-paper:{c['paper']};
        --sv-brown:{c['brown']};
        --sv-earth:{c['earth']};
        --sv-red:{c['red']};
        --sv-light:{c['paper_light']};
        --sv-line:{c['line']};
        --sv-muted:{c['muted']};
      }}

      html, body, .stApp, [data-testid="stAppViewContainer"] {{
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
        min-height:42px;
        width:100%;
        background:transparent;
        color:var(--sv-brown);
        border:1px solid transparent;
        border-radius:8px;
        text-align:left;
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
        font:30px Georgia,serif;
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

      .sv-topbar {{
        display:flex;
        justify-content:flex-end;
        align-items:center;
        gap:.7rem;
        padding:.15rem 0 .7rem;
        margin-bottom:.85rem;
        color:var(--sv-muted);
        font:.8rem 'Be Vietnam Pro',Arial,sans-serif;
        border-bottom:1px solid rgba(164,117,81,.22);
      }}

      .sv-topbar strong {{
        color:var(--sv-brown);
        font-weight:600;
      }}

      .sv-hero {{
        position:relative;
        display:grid;
        grid-template-columns:minmax(0,.97fr) minmax(0,1.03fr);
        min-height:278px;
        overflow:hidden;
        border:1px solid var(--sv-line);
        border-radius:12px;
        background:linear-gradient(
          90deg,
          #F8F0E0 0%,
          #F8F0E0 43%,
          rgba(242,232,208,.30) 64%,
          rgba(242,232,208,.02) 100%
        );
        box-shadow:0 8px 24px rgba(92,64,51,.045);
      }}

      .sv-hero-copy {{
        position:relative;
        z-index:2;
        padding:2rem 1rem 1.8rem 1.55rem;
        align-self:center;
      }}

      .sv-kicker {{
        font:600 .72rem 'Be Vietnam Pro',Arial,sans-serif;
        letter-spacing:.12em;
        color:var(--sv-brown);
        text-transform:uppercase;
        margin-bottom:.9rem;
      }}

      .sv-kicker:after {{
        content:'';
        display:inline-block;
        width:34px;
        height:1px;
        background:var(--sv-earth);
        vertical-align:middle;
        margin-left:12px;
      }}

      .sv-hero h1 {{
        font:700 clamp(2rem,2.65vw,3.05rem)/1.16 'Libre Baskerville',Georgia,serif;
        letter-spacing:-.045em;
        color:var(--sv-brown);
        margin:0 0 .8rem;
        max-width:680px;
      }}

      .sv-hero p {{
        max-width:490px;
        font:.94rem/1.75 'Be Vietnam Pro',Arial,sans-serif;
        color:var(--sv-brown);
        margin:0;
      }}

      .sv-hero-art {{
        min-height:278px;
        background-image:
          linear-gradient(
            90deg,
            #F8F0E0 0%,
            rgba(242,232,208,.18) 21%,
            rgba(242,232,208,0) 42%
          ),
          url('{hero_uri}');
        background-position:center right;
        background-size:cover;
        background-repeat:no-repeat;
      }}

      .sv-section-heading {{
        display:flex;
        align-items:center;
        gap:.75rem;
        margin:.1rem 0 .3rem;
      }}

      .sv-section-heading:before {{
        content:'';
        width:5px;
        height:32px;
        flex:0 0 5px;
        background:var(--sv-red);
        border-radius:3px;
      }}

      .sv-section-heading h2 {{
        margin:0;
        font:700 clamp(1.12rem,1.5vw,1.42rem) 'Libre Baskerville',Georgia,serif;
        color:var(--sv-brown);
      }}

      .sv-timeline-hint {{
        color:var(--sv-muted);
        font:.78rem 'Be Vietnam Pro',Arial,sans-serif;
        margin:.22rem 0 .55rem .92rem;
      }}

      .sv-period-years {{
        display:grid;
        grid-template-columns:repeat(4,minmax(0,1fr));
        text-align:center;
        margin:-.05rem 0 .68rem;
        color:var(--sv-muted);
        font:.7rem 'Be Vietnam Pro',Arial,sans-serif;
      }}

      .sv-event-card {{
        min-height:255px;
        height:100%;
        overflow:hidden;
        background:rgba(255,250,240,.76);
        border:1px solid var(--sv-line);
        border-radius:9px;
        padding:.55rem;
        box-sizing:border-box;
        transition:transform .15s ease,box-shadow .15s ease;
      }}

      .sv-event-card:hover {{
        transform:translateY(-2px);
        box-shadow:0 8px 18px rgba(92,64,51,.09);
      }}

      .sv-event-card img {{
        width:100%;
        height:112px;
        display:block;
        object-fit:cover;
        border-radius:6px;
        margin-bottom:.62rem;
      }}

      .sv-event-card h3 {{
        font:700 .87rem/1.38 'Libre Baskerville',Georgia,serif;
        color:var(--sv-brown);
        margin:0 0 .4rem;
        min-height:2.35em;
      }}

      .sv-event-date {{
        color:var(--sv-red);
        font:600 .67rem/1.45 'Be Vietnam Pro',Arial,sans-serif;
        margin-bottom:.38rem;
      }}

      .sv-event-card p {{
        color:#654C3D;
        font:.68rem/1.55 'Be Vietnam Pro',Arial,sans-serif;
        min-height:4.2em;
        margin:0 0 .5rem;
      }}

      .sv-card-arrow {{
        width:23px;
        height:23px;
        border:1px solid var(--sv-red);
        color:var(--sv-red);
        display:flex;
        align-items:center;
        justify-content:center;
        border-radius:50%;
        font-size:14px;
      }}

      .sv-continue {{
        background:linear-gradient(145deg,#F8F0E0,#EFE0C5);
        border:1px solid var(--sv-line);
        border-radius:10px;
        padding:1rem;
        box-shadow:0 8px 20px rgba(92,64,51,.04);
      }}

      .sv-continue h3 {{
        font:700 1rem/1.4 'Libre Baskerville',Georgia,serif;
        color:var(--sv-brown);
        margin:0 0 .55rem;
      }}

      .sv-continue .sv-rule {{
        color:var(--sv-red);
        margin-bottom:.65rem;
      }}

      .sv-continue img {{
        width:100%;
        height:136px;
        object-fit:cover;
        border-radius:6px;
        margin-bottom:.7rem;
      }}

      .sv-continue h4 {{
        font:700 .9rem/1.5 'Libre Baskerville',Georgia,serif;
        margin:0 0 .48rem;
        color:var(--sv-brown);
      }}

      .sv-continue p {{
        font:.73rem/1.6 'Be Vietnam Pro',Arial,sans-serif;
        color:var(--sv-muted);
        margin:0 0 .7rem;
      }}

      .sv-footer {{
        border-top:1px solid var(--sv-line);
        margin-top:1.15rem;
        padding:.72rem .1rem 0;
        color:var(--sv-muted);
        font:.7rem 'Be Vietnam Pro',Arial,sans-serif;
      }}

      .stTextInput input {{
        background:rgba(255,250,240,.98)!important;
        border:1px solid var(--sv-line)!important;
        color:var(--sv-brown)!important;
        border-radius:8px!important;
        min-height:44px;
      }}

      .stTextInput input::placeholder {{
        color:#92785E!important;
        opacity:1;
      }}

      .stTextInput input:focus {{
        border-color:var(--sv-earth)!important;
        box-shadow:0 0 0 1px var(--sv-earth)!important;
      }}

      .stButton button {{
        background:var(--sv-red);
        color:#FFF7E9;
        border:1px solid var(--sv-red);
        border-radius:8px;
        min-height:43px;
        font-family:'Be Vietnam Pro',Arial,sans-serif;
        font-weight:600;
      }}

      .stButton button:hover {{
        background:#711414;
        color:#FFF7E9;
        border-color:#711414;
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

      [data-testid="stRadio"] [role="radiogroup"] {{
        display:flex;
        flex-wrap:wrap;
        justify-content:flex-start;
        gap:.45rem .9rem;
        border-top:1px solid var(--sv-line);
        padding:.68rem .15rem .15rem;
        margin:.45rem 0 .15rem;
      }}

      [data-testid="stRadio"] [role="radiogroup"] label,
      [data-testid="stRadio"] [role="radiogroup"] label *,
      [data-testid="stRadio"] [role="radiogroup"] label p {{
        color:var(--sv-brown)!important;
        font-family:'Be Vietnam Pro',Arial,sans-serif!important;
        font-size:.79rem!important;
        opacity:1!important;
      }}

      [data-testid="stRadio"] input {{
        accent-color:var(--sv-red)!important;
      }}

      [data-testid="stMetric"] {{
        background:#F8F0E0;
        border:1px solid var(--sv-line);
        border-radius:9px;
        padding:.68rem;
      }}

      [data-testid="stExpander"] {{
        border:1px solid var(--sv-line)!important;
        border-radius:8px!important;
        background:rgba(255,250,240,.45);
      }}

      @media(max-width:1100px) {{
        .sv-hero {{
          grid-template-columns:1fr 1fr;
          min-height:250px;
        }}

        .sv-hero-copy {{
          padding:1.3rem 1rem 1.3rem 1.2rem;
        }}

        .sv-hero-art {{
          min-height:250px;
        }}

        .sv-event-card img {{
          height:96px;
        }}
      }}

      @media(max-width:850px) {{
        section[data-testid="stSidebar"] {{
          width:18rem!important;
          min-width:18rem!important;
        }}

        .sv-hero {{
          grid-template-columns:1fr;
        }}

        .sv-hero-copy {{
          padding:1.3rem 1.1rem .8rem;
        }}

        .sv-hero-art {{
          min-height:190px;
          background-position:center 38%;
        }}

        .sv-hero h1 {{
          font-size:2rem;
        }}

        .sv-event-card img {{
          height:85px;
        }}
      }}
    </style>
    """


def _navigate(
    page_key: str,
    callback: Optional[Callable[[str], None]],
) -> None:
    if callback:
        callback(page_key)
    else:
        st.session_state["home_navigation_target"] = page_key
        st.info(
            f"Bạn đã chọn trang '{page_key}'. Hãy nối nút này với bộ định tuyến hiện có trong app.py.",
            icon="ℹ️",
        )


def render_home_page(
    on_navigate: Optional[Callable[[str], None]] = None,
    on_ask_ai: Optional[Callable[[str], None]] = None,
    on_logout: Optional[Callable[[], None]] = None,
) -> None:
    """Render trang chủ. Callbacks giúp nối nút với các trang hiện có của app."""

    hero_uri = _image_data("hero_citadel.png")
    drum_uri = _image_data("dongson_drum.png")
    _ = drum_uri

    st.markdown(_css(hero_uri), unsafe_allow_html=True)

    # Sidebar: chỉ giữ nhận diện và điều hướng.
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

        nav_items = [
            ("⌂", "Tổng quan", "home"),
            ("◌", "Trợ lý AI", "ai"),
            ("◷", "Dòng thời gian", "timeline"),
            ("▤", "Thư viện tư liệu", "library"),
            ("▧", "Luyện tập", "practice"),
            ("▥", "Kết quả học tập", "results"),
        ]

        if str(st.session_state.get("user_role", "")).lower() == "admin":
            nav_items.append(("⚙", "Quản trị", "admin"))

        for icon, label, key in nav_items:
            if st.button(
                f"{icon}   {label}",
                key=f"home_nav_{key}",
                type="primary" if key == "home" else "secondary",
                use_container_width=True,
            ):
                if key == "home":
                    st.session_state["current_page"] = "home"
                    st.rerun()

                _navigate(key, on_navigate)

    # Top bar
    display_name = html.escape(
        str(
            st.session_state.get("user_name")
            or st.session_state.get("user_email")
            or "Người học"
        )
    )

    role_value = str(
        st.session_state.get("user_role", "student")
    ).lower()

    role_label = {
        "admin": "Quản trị viên",
        "teacher": "Giáo viên",
        "student": "Học sinh",
    }.get(role_value, "Người học")

    st.markdown(
        f"""
        <div class="sv-topbar">
            <span>📜　Không gian học tập lịch sử</span>
            <span>◉　<strong>{display_name}</strong> · {role_label}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Banner
    st.markdown(
        f"""
        <section class="sv-hero">
            <div class="sv-hero-copy">
                <div class="sv-kicker">Trợ lý học tập Lịch sử AI</div>
                <h1>Mở dòng thời gian,<br>hiểu chuyện nước nhà</h1>
                <p>
                    Khám phá lịch sử Việt Nam qua sự kiện, nhân vật<br>
                    và nguồn tư liệu đáng tin cậy.
                </p>
            </div>
            <div class="sv-hero-art"
                 role="img"
                 aria-label="Minh họa kiến trúc thành cổ Việt Nam">
            </div>
        </section>
        """,
        unsafe_allow_html=True,
    )

    # Ô hỏi AI: input và button cùng một hàng.
    search_left, search_button = st.columns(
        [5.3, 1.35],
        gap="small",
    )

    with search_left:
        prompt = st.text_input(
            "Câu hỏi lịch sử",
            placeholder="Bạn muốn tìm hiểu điều gì về lịch sử Việt Nam?",
            label_visibility="collapsed",
            key="home_ai_prompt_input",
        )

    with search_button:
        ask_clicked = st.button(
            "✧  Hỏi trợ lý AI  →",
            key="home_ask_ai",
            type="primary",
            use_container_width=True,
        )

    if ask_clicked:
        if prompt.strip():
            if on_ask_ai:
                on_ask_ai(prompt.strip())
            else:
                st.session_state["home_prompt_for_ai"] = prompt.strip()
                _navigate("ai", on_navigate)
        else:
            st.warning("Hãy nhập câu hỏi bạn muốn tìm hiểu.")

    st.markdown("<div style='height:.45rem'></div>", unsafe_allow_html=True)

    # Timeline và thẻ tiếp tục khám phá.
    main_col, side_col = st.columns(
        [3.25, 1.05],
        gap="medium",
    )

    with main_col:
        st.markdown(
            """
            <div class="sv-section-heading">
                <h2>Khám phá theo dòng thời gian</h2>
            </div>
            <div class="sv-timeline-hint">
                Chọn một thời kỳ để xem những dấu mốc tiêu biểu
            </div>
            """,
            unsafe_allow_html=True,
        )

        period_names = list(PERIODS.keys())

        if "home_selected_period" not in st.session_state:
            st.session_state["home_selected_period"] = "Đại Việt"

        selected_period = st.radio(
            "Chọn thời kỳ lịch sử",
            period_names,
            key="home_selected_period",
            horizontal=True,
            label_visibility="collapsed",
        )

        years_html = (
            "<div class='sv-period-years'>"
            + "".join(
                f"<span>{html.escape(PERIODS[name]['years'])}</span>"
                for name in period_names
            )
            + "</div>"
        )

        st.markdown(years_html, unsafe_allow_html=True)

        events = PERIODS[selected_period]["events"]
        event_cols = st.columns(4, gap="small")

        for idx, (col, event) in enumerate(zip(event_cols, events)):
            with col:
                image_uri = _image_data(event["image"])
                title = html.escape(event["title"])
                date = html.escape(event["date"])
                desc = html.escape(event["description"])

                image_tag = (
                    f'<img src="{image_uri}" alt="Minh họa: {title}">'
                    if image_uri
                    else ""
                )

                st.markdown(
                    f"""
                    <article class="sv-event-card">
                        {image_tag}
                        <h3>{title}</h3>
                        <div class="sv-event-date">{date}</div>
                        <p>{desc}</p>
                        <div class="sv-card-arrow">→</div>
                    </article>
                    """,
                    unsafe_allow_html=True,
                )

                if st.button(
                    "Xem sự kiện",
                    key=f"home_event_{selected_period}_{idx}",
                    type="secondary",
                    use_container_width=True,
                ):
                    st.session_state["selected_history_event"] = event
                    _navigate("event_detail", on_navigate)

    with side_col:
        story_uri = _image_data("tranh_su.png")

        story_img = (
            f'<img src="{story_uri}" alt="Minh họa lịch sử Việt Nam">'
            if story_uri
            else ""
        )

        st.markdown(
            f"""
            <aside class="sv-continue">
                <h3>Tiếp tục khám phá</h3>
                <div class="sv-rule">✣ ─────────</div>
                {story_img}
                <h4>
                    Vì sao nhà Trần<br>
                    lại ba lần đánh bại quân Nguyên Mông?
                </h4>
                <p>
                    Khám phá nguyên nhân, diễn biến và bài học lịch sử.
                </p>
            </aside>
            """,
            unsafe_allow_html=True,
        )

        if st.button(
            "Mở dòng thời gian  →",
            key="home_open_timeline",
            type="primary",
            use_container_width=True,
        ):
            _navigate("timeline", on_navigate)

    st.markdown(
        """
        <div class="sv-footer">
            ◈　Tư liệu, niên đại và nguồn tham khảo nên được hiển thị
            cùng từng nội dung lịch sử.
        </div>
        """,
        unsafe_allow_html=True,
    )