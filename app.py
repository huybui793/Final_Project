
import os
import tempfile
import uuid

import streamlit as st

from core.pdf_process import (
    load_and_split_pdf,
    create_vector_store,
    create_retriever,
    add_documents_to_retriever,
    file_sha256,
    is_file_indexed,
    mark_file_indexed,
)

from core.exam_process import (
    is_history_document,
    generate_exam_questions,
)

from database.database import (
    create_chat,
    get_all_chats,
    create_exam,
    get_all_exams,
    get_exam_by_id,
    submit_exam,
    save_quiz_result,
    get_user_by_id,
)

from auth_ui import render_auth_page
from slide_ui import render_slide_creator
from report_ui import render_exam_report
from suviet_portal import render_suviet_portal


st.set_page_config(
    page_title="Trợ lý học tập Lịch sử AI",
    page_icon="📜",
    layout="wide",
)


# ============================================================
# 1. XÁC THỰC NGƯỜI DÙNG
# ============================================================

if "user_id" not in st.session_state:
    render_auth_page()
    st.stop()


current_user = get_user_by_id(st.session_state.user_id)

if (
    not current_user
    or current_user.get("is_active", True) is False
):
    for key in [
        "user_id",
        "user_name",
        "user_email",
        "user_role",
        "current_chat_id",
        "current_page",
        "auth_view",
    ]:
        st.session_state.pop(key, None)

    st.error(
        "Tài khoản không tồn tại hoặc đã bị khóa. "
        "Vui lòng đăng nhập lại."
    )
    st.stop()


st.session_state.user_name = current_user.get("name", "")
st.session_state.user_email = current_user.get("email", "")
st.session_state.user_role = current_user.get("role", "student")


# ============================================================
# 2. CÁC HÀM DÙNG CHUNG
# ============================================================

def new_chat():
    """Tạo cuộc trò chuyện mới cho tài khoản đang đăng nhập."""

    chat_id = str(uuid.uuid4())

    create_chat(
        chat_id,
        st.session_state.user_id,
        "Cuộc trò chuyện mới",
    )

    st.session_state.current_chat_id = chat_id

    return chat_id


def clear_exam_state():
    """Xóa trạng thái bài kiểm tra."""

    for key in [
        "current_exam_id",
        "exam_submitted",
        "exam_score",
        "exam_results_detail",
        "report_videos",
    ]:
        st.session_state.pop(key, None)


def clear_slide_state():
    """Xóa trạng thái tạo slide."""

    for key in [
        "view",
        "slides",
        "slide_index",
        "slide_topic",
        "gamma_result",
    ]:
        st.session_state.pop(key, None)


def ensure_rag_resources():
    """Khởi tạo vector store và retriever khi cần sử dụng AI."""

    if st.session_state.get("vector_store") is None:
        st.session_state.vector_store = create_vector_store()

    if st.session_state.get("retriever") is None:
        st.session_state.retriever = create_retriever(
            st.session_state.vector_store
        )

    return (
        st.session_state.retriever,
        st.session_state.vector_store,
    )


def logout_from_slide_page():
    """Đăng xuất và xóa session."""

    for key in list(st.session_state.keys()):
        st.session_state.pop(key, None)

    st.rerun()


# ============================================================
# 3. KHỞI TẠO LỊCH SỬ CHAT
# ============================================================

if "current_chat_id" not in st.session_state:
    st.session_state.current_chat_id = None


if st.session_state.current_chat_id is None:

    user_chats = get_all_chats(
        st.session_state.user_id
    )

    if user_chats:
        st.session_state.current_chat_id = user_chats[0][0]

    else:
        new_chat()


# ============================================================
# 4. SIDEBAR - CÁC CHỨC NĂNG HỌC TẬP HIỆN CÓ
# ============================================================

def render_workspace_tools_sidebar(standalone=False):
    """
    Giữ lại các chức năng:
    - Tạo cuộc trò chuyện mới
    - Tạo slide
    - Upload PDF cho trợ lý AI
    - Xem lịch sử chat
    - Giáo viên tạo bài kiểm tra
    - Học sinh chọn bài kiểm tra
    """

    with st.sidebar:

        # Thông tin tài khoản khi đang mở trang tạo slide riêng
        if standalone:

            role = st.session_state.get(
                "user_role",
                "student",
            )

            role_label = {
                "admin": "Quản trị viên",
                "teacher": "Giáo viên",
                "student": "Học sinh",
            }.get(role, role)

            st.markdown(
                f"**{st.session_state.get('user_name', '')}** "
                f"· {role_label}"
            )

            st.caption(
                st.session_state.get("user_email", "")
            )

            if st.button(
                "Đăng xuất",
                key="slide_logout_btn",
                use_container_width=True,
            ):
                logout_from_slide_page()

            st.divider()

        # Tạo chat mới
        if st.button(
            "➕ Cuộc trò chuyện mới",
            key="suviet_new_chat",
            use_container_width=True,
        ):
            new_chat()
            clear_slide_state()

            st.session_state.current_page = "ai"

            st.rerun()

        # Tạo slide
        if st.button(
            "🖼️ Tạo slide",
            key="suviet_open_slides",
            use_container_width=True,
        ):
            st.session_state.view = "slides"
            st.rerun()

        # Upload PDF
        with st.expander(
            "📄 Thêm tài liệu PDF vào trợ lý AI",
            expanded=False,
        ):

            uploaded_file = st.file_uploader(
                "Chọn file PDF",
                type=["pdf"],
                key="suviet_rag_upload",
            )

            if uploaded_file is not None:

                if st.button(
                    "Xử lý tài liệu",
                    key="suviet_process_doc_button",
                    use_container_width=True,
                ):

                    temp_path = None

                    try:
                        with tempfile.NamedTemporaryFile(
                            prefix="suviet_upload_",
                            suffix=".pdf",
                            delete=False,
                        ) as temp_file:

                            temp_file.write(
                                uploaded_file.getbuffer()
                            )

                            temp_path = temp_file.name

                        with st.spinner(
                            "Đang xử lý tài liệu PDF..."
                        ):

                            file_hash = file_sha256(temp_path)

                            if is_file_indexed(file_hash):
                                already_indexed = True

                            else:
                                already_indexed = False

                                documents = load_and_split_pdf(
                                    temp_path,
                                    display_name=uploaded_file.name,
                                )

                                retriever, _ = ensure_rag_resources()

                                add_documents_to_retriever(
                                    retriever,
                                    documents,
                                )

                                mark_file_indexed(
                                    file_hash,
                                    uploaded_file.name,
                                )

                        if already_indexed:
                            st.info(
                                "Tài liệu này đã có trong trợ lý AI, "
                                "không cần xử lý lại."
                            )

                        else:
                            st.success(
                                "Đã thêm tài liệu vào trợ lý AI "
                                f"({len(documents)} trang)."
                            )

                    except Exception as exc:
                        st.error(
                            f"Không xử lý được tài liệu: {exc}"
                        )

                    finally:
                        if (
                            temp_path
                            and os.path.exists(temp_path)
                        ):
                            try:
                                os.remove(temp_path)
                            except OSError:
                                pass

        # Lịch sử chat
        with st.expander(
            "💬 Lịch sử trò chuyện",
            expanded=False,
        ):

            try:
                user_chats = get_all_chats(
                    st.session_state.user_id
                )

            except Exception as exc:
                user_chats = []
                st.warning(
                    f"Không tải được lịch sử trò chuyện: {exc}"
                )

            if not user_chats:
                st.caption("Chưa có cuộc trò chuyện.")

            else:
                for chat_id, title in user_chats:

                    current = (
                        chat_id
                        == st.session_state.current_chat_id
                    )

                    label = (
                        ("● " if current else "　")
                        + (title or "Cuộc trò chuyện")
                    )

                    if st.button(
                        label,
                        key=f"suviet_select_chat_{chat_id}",
                        use_container_width=True,
                    ):

                        st.session_state.current_chat_id = chat_id

                        st.session_state.current_page = "ai"

                        st.session_state.pop(
                            "_sv_ai_history_chat_id",
                            None,
                        )

                        st.rerun()

        # Chức năng dành cho giáo viên
        role = str(
            st.session_state.get(
                "user_role",
                "student",
            )
        ).lower()

        if role == "teacher":

            with st.expander(
                "📝 Tạo bài kiểm tra",
                expanded=False,
            ):

                exam_file = st.file_uploader(
                    "Upload tài liệu để tạo đề",
                    type=["pdf"],
                    key="suviet_exam_upload",
                )

                exam_title = st.text_input(
                    "Tên bài kiểm tra",
                    key="suviet_exam_title",
                )

                if (
                    exam_file is not None
                    and st.button(
                        "Kiểm tra & Tạo đề",
                        key="suviet_create_exam_btn",
                        use_container_width=True,
                    )
                ):

                    temp_path = None

                    try:
                        with tempfile.NamedTemporaryFile(
                            prefix="suviet_exam_",
                            suffix=".pdf",
                            delete=False,
                        ) as temp_file:

                            temp_file.write(
                                exam_file.getbuffer()
                            )

                            temp_path = temp_file.name

                        with st.spinner(
                            "Đang đọc tài liệu và tạo câu hỏi..."
                        ):

                            documents = load_and_split_pdf(
                                temp_path,
                                display_name=exam_file.name,
                            )

                            # Lấy mẫu 5 trang rải đều thay vì 5 trang đầu
                            # (thường là bìa, mục lục, lời nói đầu).
                            page_step = max(1, len(documents) // 5)

                            full_text = "\n".join(
                                doc.page_content
                                for doc in documents[::page_step][:5]
                            )

                            if not is_history_document(full_text):

                                st.error(
                                    "Tài liệu này không thuộc "
                                    "lĩnh vực Lịch sử. "
                                    "Vui lòng chọn tài liệu khác."
                                )

                            else:

                                questions = generate_exam_questions(
                                    full_text
                                )

                                exam_id = str(uuid.uuid4())

                                title = (
                                    exam_title.strip()
                                    or f"Bài kiểm tra {exam_file.name}"
                                )

                                create_exam(
                                    exam_id,
                                    st.session_state.user_id,
                                    title,
                                    questions,
                                )

                                st.success(
                                    f"Đã tạo bài kiểm tra "
                                    f"'{title}' ({len(questions)} câu)."
                                )

                    except Exception as exc:
                        st.error(
                            f"Không tạo được đề kiểm tra: {exc}"
                        )

                    finally:
                        if (
                            temp_path
                            and os.path.exists(temp_path)
                        ):
                            try:
                                os.remove(temp_path)
                            except OSError:
                                pass

        # Chức năng dành cho học sinh
        elif role == "student":

            with st.expander(
                "📚 Bài kiểm tra của giáo viên",
                expanded=False,
            ):

                try:
                    all_exams = get_all_exams()

                except Exception as exc:
                    all_exams = []

                    st.warning(
                        f"Không tải được danh sách bài kiểm tra: {exc}"
                    )

                if all_exams:

                    exam_titles = {
                        exam["exam_id"]: exam["title"]
                        for exam in all_exams
                    }

                    selected_exam_id = st.selectbox(
                        "Chọn bài kiểm tra",
                        options=list(exam_titles.keys()),
                        format_func=lambda value: exam_titles[value],
                        key="suviet_select_exam",
                    )

                    if st.button(
                        "Bắt đầu làm bài",
                        key="suviet_start_exam_btn",
                        use_container_width=True,
                    ):

                        clear_exam_state()
                        clear_slide_state()

                        st.session_state.current_exam_id = (
                            selected_exam_id
                        )

                        st.rerun()

                else:
                    st.info("Chưa có bài kiểm tra nào.")


# ============================================================
# 5. LUỒNG LÀM BÀI KIỂM TRA
# ============================================================

in_exam = (
    st.session_state.get("user_role") == "student"
    and "current_exam_id" in st.session_state
)


if in_exam:

    st.markdown(
        """
        <style>
        [data-testid="stSidebar"] {
            display: none;
        }

        [data-testid="stSidebarCollapsedControl"] {
            display: none;
        }

        [data-testid="collapsedControl"] {
            display: none;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    exam = get_exam_by_id(
        st.session_state.current_exam_id
    )

    if not exam:

        st.error("Không tìm thấy bài kiểm tra này.")

        clear_exam_state()

        st.stop()

    exam_id = exam["exam_id"]

    # Chưa nộp bài
    if not st.session_state.get(
        "exam_submitted",
        False,
    ):

        if st.button(
            "← Thoát bài kiểm tra",
            key="exit_exam_btn",
        ):

            clear_exam_state()
            st.rerun()

        st.title(f"📝 {exam['title']}")

        user_answers = {}

        for i, question in enumerate(
            exam["questions"]
        ):

            st.write(
                f"**Câu {i + 1}: {question['question']}**"
            )

            user_answers[i] = st.radio(
                "",
                question["options"],
                key=f"exam_q_{exam_id}_{i}",
                index=None,
                label_visibility="collapsed",
            )

        if st.button(
            "Nộp bài",
            key="submit_exam_btn",
        ):

            unanswered = [
                i + 1
                for i, answer in user_answers.items()
                if answer is None
            ]

            if unanswered:

                st.error(
                    "Bạn chưa trả lời câu "
                    + ", ".join(map(str, unanswered))
                    + "."
                )

            else:

                score = 0
                answers_to_save = {}
                results_detail = []

                for i, question in enumerate(
                    exam["questions"]
                ):

                    is_correct = (
                        str(user_answers[i]).strip()[:1].upper()
                        == str(question["correct_answer"]).strip()[:1].upper()
                    )

                    score += int(is_correct)

                    save_quiz_result(
                        st.session_state.user_id,
                        question.get("topic", "Lịch sử"),
                        question["question"],
                        is_correct,
                    )

                    answers_to_save[str(i)] = user_answers[i]

                    results_detail.append(
                        {
                            "question": question["question"],
                            "topic": question.get(
                                "topic",
                                "Lịch sử",
                            ),
                            "options": question["options"],
                            "selected": user_answers[i],
                            "correct_answer": question["correct_answer"],
                            "is_correct": is_correct,
                        }
                    )

                submit_exam(
                    exam_id,
                    st.session_state.user_id,
                    answers_to_save,
                    score,
                    len(exam["questions"]),
                )

                st.session_state.exam_submitted = True
                st.session_state.exam_score = score
                st.session_state.exam_results_detail = results_detail

                st.rerun()

    # Đã nộp bài
    else:

        st.title(f"📝 {exam['title']}")

        score = st.session_state.exam_score
        total = len(exam["questions"])

        st.success(
            f"Bạn đúng {score}/{total} câu "
            f"({round(score / total * 100)}%)"
        )

        render_exam_report(
            st.session_state.exam_results_detail,
            st.session_state.user_id,
        )

        st.divider()

        st.subheader("Chi tiết đáp án")

        for i, result in enumerate(
            st.session_state.exam_results_detail
        ):

            st.write(
                f"**Câu {i + 1}: {result['question']}**"
            )

            for option in result["options"]:

                if (
                    option.strip()[:1].upper()
                    == str(result["correct_answer"]).strip()[:1].upper()
                ):

                    st.markdown(
                        f"✅ {option} *(đáp án đúng)*"
                    )

                elif (
                    option == result["selected"]
                    and not result["is_correct"]
                ):

                    st.markdown(
                        f"❌ {option} *(bạn đã chọn)*"
                    )

                else:
                    st.write(option)

            st.write("")

        if st.button(
            "Quay lại",
            key="back_from_exam",
        ):

            clear_exam_state()
            st.rerun()

    st.stop()


# ============================================================
# 6. MÀN HÌNH TẠO SLIDE
# ============================================================

if st.session_state.get("view") == "slides":

    # slide_ui đọc st.session_state.retriever; khởi tạo trước để không
    # lỗi khi người dùng mở "Tạo slide" trước khi hỏi AI hay upload PDF.
    ensure_rag_resources()

    render_workspace_tools_sidebar(
        standalone=True
    )

    render_slide_creator()

    st.stop()


# ============================================================
# 7. CÁC TRANG SỬ VIỆT
# ============================================================

# Giao diện Portal sẽ tự xử lý:
# - Trang Home
# - Trợ lý AI
# - Dòng thời gian
# - Thư viện tư liệu
# - Luyện tập
# - Kết quả học tập
# - Quản trị Admin
#
# Vector store và retriever được khởi tạo theo nhu cầu
# trong suviet_portal.py.

render_suviet_portal()


# ============================================================
# 8. CÁC TIỆN ÍCH SIDEBAR HIỆN CÓ
# ============================================================

# Giữ lại các chức năng PDF, lịch sử chat, tạo/chọn đề,
# và tạo slide ở dạng nhóm thu gọn.

if st.session_state.get("current_page") != "admin":

    render_workspace_tools_sidebar(
        standalone=False
    )


# Dừng để phần giao diện cũ không render bên dưới Portal.
st.stop()
