
import streamlit as st
import pandas as pd

from database.database import (
    admin_list_users,
    admin_set_user_role,
    admin_set_user_active,
    admin_dashboard_stats,
    admin_get_audit_logs,
)


def render_admin_page():
    actor_id = st.session_state.get("user_id")

    # Sidebar
    st.sidebar.title("🛡️ Quản trị")
    st.sidebar.write(st.session_state.get("user_email", ""))

    if st.sidebar.button("Đăng xuất", key="admin_logout"):
        for key in list(st.session_state.keys()):
            st.session_state.pop(key, None)
        st.rerun()

    st.title("🛡️ Trang quản trị Admin")
    st.caption("Quản lý tài khoản và theo dõi hoạt động hệ thống.")

    # Kiểm tra quyền Admin và lấy thống kê
    try:
        stats = admin_dashboard_stats(actor_id)
    except PermissionError:
        st.error("Bạn không có quyền truy cập trang này.")
        st.stop()

    # Tổng quan hệ thống
    st.subheader("Tổng quan hệ thống")

    metrics = [
        ("Tổng người dùng", "total_users"),
        ("Đang hoạt động", "active_users"),
        ("Giáo viên", "teachers"),
        ("Học sinh", "students"),
        ("Admin", "admins"),
        ("Cuộc trò chuyện", "total_chats"),
        ("Bài kiểm tra", "total_exams"),
        ("Lượt nộp bài", "total_submissions"),
    ]

    columns = st.columns(4)

    for index, (label, key) in enumerate(metrics):
        with columns[index % 4]:
            st.metric(label, stats.get(key, 0))

    st.divider()
    st.subheader("Quản lý người dùng")

    try:
        users = admin_list_users(actor_id) or []
    except PermissionError:
        st.error("Bạn không có quyền xem danh sách người dùng.")
        st.stop()

    # Chuẩn hóa dữ liệu để tránh thiếu trường
    normalized_users = []

    for user in users:
        if not isinstance(user, dict):
            continue

        normalized_users.append({
            **user,
            "user_id": user.get("user_id"),
            "name": user.get("name") or "Chưa có tên",
            "email": user.get("email") or "Chưa có email",
            "role": user.get("role") or "student",
            "is_active": user.get("is_active", True),
        })

    # Không thể quản lý tài khoản nếu thiếu user_id
    manageable_users = [
        user for user in normalized_users
        if user.get("user_id")
    ]

    if not normalized_users:
        st.info("Chưa có người dùng.")
    else:
        search = st.text_input(
            "Tìm theo email hoặc họ tên",
            key="admin_user_search",
            placeholder="Nhập email hoặc họ tên...",
        )

        df = pd.DataFrame(normalized_users)

        # Bảo đảm các cột tìm kiếm luôn tồn tại
        if "email" not in df.columns:
            df["email"] = ""

        if "name" not in df.columns:
            df["name"] = ""

        email_match = df["email"].astype(str).str.contains(
            search, case=False, na=False, regex=False
        )
        name_match = df["name"].astype(str).str.contains(
            search, case=False, na=False, regex=False
        )

        filtered = df[email_match | name_match] if search else df

        display_columns = [
            "name",
            "email",
            "role",
            "is_active",
            "created_at",
        ]

        available_columns = [
            column for column in display_columns
            if column in filtered.columns
        ]

        st.dataframe(
            filtered[available_columns],
            use_container_width=True,
            hide_index=True,
        )

        # Chỉ tạo lựa chọn từ tài khoản có user_id
        options = {}

        for user in manageable_users:
            name = user.get("name") or "Chưa có tên"
            email = user.get("email") or "Chưa có email"
            user_id = user["user_id"]

            # Thêm ID để phân biệt các tài khoản trùng tên/email
            label = f"{name} — {email} ({user_id})"
            options[label] = user_id

        if not options:
            st.warning(
                "Không có tài khoản hợp lệ để quản lý. "
                "Hãy kiểm tra dữ liệu user_id trong MongoDB."
            )
        else:
            selected_label = st.selectbox(
                "Chọn tài khoản cần quản lý",
                list(options.keys()),
                key="admin_selected_user",
            )

            target_id = options[selected_label]

            target = next(
                user for user in manageable_users
                if user["user_id"] == target_id
            )

            col1, col2 = st.columns(2)

            # Cập nhật vai trò
            with col1:
                st.markdown("#### Phân quyền")

                valid_roles = ["student", "teacher", "admin"]
                current_role = target.get("role", "student")

                if current_role not in valid_roles:
                    current_role = "student"

                new_role = st.selectbox(
                    "Vai trò mới",
                    valid_roles,
                    index=valid_roles.index(current_role),
                    key=f"admin_role_{target_id}",
                    format_func=lambda role: {
                        "student": "Học sinh (student)",
                        "teacher": "Giáo viên (teacher)",
                        "admin": "Quản trị viên (admin)",
                    }.get(role, role),
                )

                if st.button(
                    "Cập nhật vai trò",
                    key=f"admin_update_role_{target_id}",
                    use_container_width=True,
                ):
                    try:
                        admin_set_user_role(
                            actor_id,
                            target_id,
                            new_role,
                        )
                        st.success("Đã cập nhật vai trò.")
                        st.rerun()
                    except (ValueError, PermissionError) as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        st.error(f"Không thể cập nhật vai trò: {exc}")

            # Khóa / mở khóa tài khoản
            with col2:
                st.markdown("#### Trạng thái tài khoản")

                active = target.get("is_active", True)

                st.write(
                    "Trạng thái hiện tại:",
                    "🟢 Đang hoạt động" if active else "🔒 Đã khóa",
                )

                if active:
                    if st.button(
                        "Khóa tài khoản",
                        key=f"admin_lock_{target_id}",
                        use_container_width=True,
                    ):
                        try:
                            admin_set_user_active(
                                actor_id,
                                target_id,
                                False,
                            )
                            st.success("Đã khóa tài khoản.")
                            st.rerun()
                        except (ValueError, PermissionError) as exc:
                            st.error(str(exc))
                        except Exception as exc:
                            st.error(f"Không thể khóa tài khoản: {exc}")
                else:
                    if st.button(
                        "Mở khóa tài khoản",
                        key=f"admin_unlock_{target_id}",
                        use_container_width=True,
                    ):
                        try:
                            admin_set_user_active(
                                actor_id,
                                target_id,
                                True,
                            )
                            st.success("Đã mở khóa tài khoản.")
                            st.rerun()
                        except (ValueError, PermissionError) as exc:
                            st.error(str(exc))
                        except Exception as exc:
                            st.error(f"Không thể mở khóa tài khoản: {exc}")

    # Nhật ký quản trị
    st.divider()
    st.subheader("Nhật ký quản trị")

    limit = st.selectbox(
        "Số bản ghi",
        [50, 100, 200, 500],
        index=1,
        key="admin_audit_limit",
    )

    try:
        logs = admin_get_audit_logs(actor_id, limit=limit) or []

        if logs:
            logs_df = pd.DataFrame(logs)

            # Không hiển thị MongoDB ObjectId trực tiếp nếu có
            if "_id" in logs_df.columns:
                logs_df["_id"] = logs_df["_id"].astype(str)

            st.dataframe(
                logs_df,
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Chưa có nhật ký quản trị.")

    except PermissionError:
        st.error("Bạn không có quyền xem nhật ký quản trị.")
    except Exception as exc:
        st.error(f"Không thể tải nhật ký quản trị: {exc}")
