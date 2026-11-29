"""Nâng một tài khoản đã đăng ký thành Admin (dùng một lần khi mới cài đặt).

    python scripts/bootstrap_admin.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.db import users  # noqa: E402
from backend.db.audit import write_audit_log  # noqa: E402
from backend.db.mongo import USERS, collection  # noqa: E402
from backend.security import normalize_email  # noqa: E402


def main() -> None:
    print("=== Thiết lập Admin ban đầu ===")
    email = normalize_email(input("Email của tài khoản đã đăng ký: "))
    if input(f"Xác nhận nâng {email} thành Admin? Nhập YES để tiếp tục: ").strip() != "YES":
        print("Đã hủy.")
        return

    user = collection(USERS).find_one({"email": email})
    if not user:
        print("Không tìm thấy tài khoản. Hãy đăng ký tài khoản thông thường trước.")
        return
    if not users.is_active(user):
        print("Tài khoản đang bị khóa. Hãy xử lý trạng thái trước.")
        return
    if users.role_of(user) == "admin":
        print("Tài khoản này đã là Admin.")
        return

    old_role = users.role_of(user)
    users.update_user(user["user_id"], {"role": "admin"})
    write_audit_log({"user_id": "bootstrap", "email": "local-bootstrap"}, "bootstrap_admin", user["user_id"],
                    {"email": email, "old_role": old_role, "new_role": "admin"})
    print("Đã cấp quyền Admin thành công.")


if __name__ == "__main__":
    main()
