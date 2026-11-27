import sys
from pathlib import Path

# Cho phép import database khi chạy script từ thư mục scripts.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from database.database import (
    users_col,
    admin_audit_logs_col,
    now_iso,
)


def main():
    print("=== Thiết lập Admin ban đầu ===")
    email = input("Email của tài khoản đã đăng ký: ").strip().lower()

    confirm = input(
        f"Xác nhận nâng {email} thành Admin? Nhập YES để tiếp tục: "
    ).strip()

    if confirm != "YES":
        print("Đã hủy.")
        return

    user = users_col.find_one({"email": email})

    if not user:
        print(
            "Không tìm thấy tài khoản. "
            "Hãy đăng ký tài khoản thông thường trước."
        )
        return

    if user.get("is_active", True) is False:
        print("Tài khoản đang bị khóa. Hãy xử lý trạng thái trước.")
        return

    if user.get("role") == "admin":
        print("Tài khoản này đã là Admin.")
        return

    old_role = user.get("role", "student")

    result = users_col.update_one(
        {
            "user_id": user["user_id"],
            "role": old_role,
        },
        {"$set": {"role": "admin"}},
    )

    if result.modified_count != 1:
        print("Không cập nhật được. Hãy kiểm tra lại tài khoản.")
        return

    admin_audit_logs_col.insert_one({
        "actor_user_id": "bootstrap",
        "actor_email": "local-bootstrap",
        "action": "bootstrap_admin",
        "target_user_id": user["user_id"],
        "details": {
            "email": email,
            "old_role": old_role,
            "new_role": "admin",
        },
        "timestamp": now_iso(),
    })

    print("Đã cấp quyền Admin thành công.")


if __name__ == "__main__":
    main()