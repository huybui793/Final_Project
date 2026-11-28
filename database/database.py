
import os
import hashlib
import hmac
import re
from datetime import datetime, timezone

from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError
from dotenv import load_dotenv
from argon2 import PasswordHasher
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError,
)

load_dotenv()

mongo_uri = os.getenv("MONGO_URI")
if not mongo_uri:
    raise RuntimeError("Chưa cấu hình MONGO_URI trong file .env")

client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
db = client["history_ai_assistant"]

# Collections
users_col = db["users"]
chats_col = db["chats"]
messages_col = db["messages"]
exams_col = db["exams"]
exam_submissions_col = db["exam_submissions"]
quiz_results_col = db["quiz_results"]
admin_audit_logs_col = db["admin_audit_logs"]
practice_results_col = db["practice_results"]
exam_attempts_col = db["exam_attempts"]  # thời điểm học sinh bắt đầu bài kiểm tra (server giữ giờ)

password_hasher = PasswordHasher()
VALID_ROLES = {"student", "teacher", "admin"}


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def ensure_indexes():
    """Tạo index một lần khi nạp module; không làm sập app nếu thất bại.

    Unique index trên email/user_id chặn đăng ký trùng khi hai request
    đến cùng lúc (find_one + insert_one không đủ an toàn).
    """
    specs = [
        (users_col, "email", {"unique": True}),
        (users_col, "user_id", {"unique": True}),
        (chats_col, [("user_id", 1), ("_id", -1)], {}),
        (messages_col, [("chat_id", 1), ("_id", 1)], {}),
        (quiz_results_col, "user_id", {}),
        (practice_results_col, "user_id", {}),
        (exams_col, "exam_id", {}),
        (exams_col, "created_by", {}),
        # Mỗi học sinh chỉ có một bài nộp / một lần bắt đầu cho mỗi bài kiểm tra.
        (exam_submissions_col, [("exam_id", 1), ("student_id", 1)], {"unique": True}),
        (exam_attempts_col, [("exam_id", 1), ("user_id", 1)], {"unique": True}),
    ]
    # Tạo từng index riêng: một index lỗi (ví dụ dữ liệu cũ bị trùng) không chặn các index còn lại.
    for col, keys, opts in specs:
        try:
            col.create_index(keys, **opts)
        except Exception as exc:
            print(f"[DB] Không tạo được index {keys} trên {col.name}: {exc}")


ensure_indexes()


# =========================================================
# USERS / AUTHENTICATION
# =========================================================

def hash_password(password):
    """Mật khẩu mới được băm bằng Argon2."""
    return password_hasher.hash(password)


def _verify_password(password, stored_hash):
    """Xác minh Argon2; hỗ trợ SHA-256 cũ để nâng cấp khi đăng nhập."""
    if not stored_hash:
        return False, None

    if stored_hash.startswith("$argon2"):
        try:
            valid = password_hasher.verify(stored_hash, password)
            new_hash = (
                password_hasher.hash(password)
                if valid and password_hasher.check_needs_rehash(stored_hash)
                else None
            )
            return valid, new_hash
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False, None

    # Tương thích với tài khoản đã lưu bằng SHA-256 trước đây.
    legacy_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
    if hmac.compare_digest(stored_hash, legacy_hash):
        return True, password_hasher.hash(password)

    return False, None


def register_user(user_id, email, password, name, role="student"):
    """
    Đăng ký tài khoản thông thường.
    Không cho người dùng tự chọn quyền Admin.
    Tham số role được giữ để tránh lỗi với code cũ,
    nhưng giá trị truyền vào sẽ không được sử dụng.
    """
    email = email.strip().lower()

    if users_col.find_one({"email": email}):
        return False

    try:
        users_col.insert_one({
            "user_id": user_id,
            "email": email,
            "name": name.strip(),
            "password_hash": hash_password(password),
            "role": "student",
            "is_active": True,
            "created_at": now_iso(),
        })
    except DuplicateKeyError:
        return False
    return True


def verify_login(email, password):
    user = users_col.find_one({"email": email.strip().lower()})

    if not user:
        return None, None, None

    # Tài khoản cũ chưa có is_active được xem là đang hoạt động.
    if user.get("is_active", True) is False:
        return None, None, None

    valid, upgraded_hash = _verify_password(
        password, user.get("password_hash", "")
    )

    if not valid:
        return None, None, None

    if upgraded_hash:
        users_col.update_one(
            {"_id": user["_id"]},
            {"$set": {"password_hash": upgraded_hash}},
        )

    return (
        user["user_id"],
        user.get("name", ""),
        user.get("role", "student"),
    )


def get_user_by_id(user_id):
    """Lấy thông tin tài khoản mới nhất, không trả về password_hash."""
    user = users_col.find_one(
        {"user_id": user_id},
        {"_id": 0, "password_hash": 0},
    )
    return user


# =========================================================
# ADMIN AUTHORIZATION AND AUDIT LOG
# =========================================================

def _require_admin(actor_id):
    """Mỗi thao tác quản trị phải xác minh quyền từ MongoDB."""
    admin = users_col.find_one({
        "user_id": actor_id,
        "role": "admin",
        "is_active": {"$ne": False},
    })

    if not admin:
        raise PermissionError("Bạn không có quyền thực hiện thao tác này.")

    return admin


def _write_admin_log(actor, action, target_user_id=None, details=None):
    admin_audit_logs_col.insert_one({
        "actor_user_id": actor.get("user_id"),
        "actor_email": actor.get("email"),
        "action": action,
        "target_user_id": target_user_id,
        "details": details or {},
        "timestamp": now_iso(),
    })


def write_admin_log(actor, action, target_user_id=None, details=None):
    """Ghi nhật ký thao tác quản trị cho các route REST. Lỗi ghi log không làm hỏng thao tác chính."""
    try:
        _write_admin_log(actor, action, target_user_id, details)
    except Exception as exc:
        print(f"[AUDIT] Không ghi được nhật ký '{action}': {exc}")


def admin_list_users(actor_id, search=""):
    """Liệt kê tài khoản cho trang Admin, không trả về mật khẩu."""
    _require_admin(actor_id)

    query = {}
    search = search.strip()

    if search:
        escaped = re.escape(search)
        query["$or"] = [
            {"name": {"$regex": escaped, "$options": "i"}},
            {"email": {"$regex": escaped, "$options": "i"}},
            {"user_id": {"$regex": escaped, "$options": "i"}},
        ]

    projection = {
        "_id": 0,
        "password_hash": 0,
    }

    users = list(
        users_col.find(query, projection).sort("created_at", -1)
    )

    # Tương thích với tài khoản được tạo trước khi có is_active.
    for user in users:
        user.setdefault("role", "student")
        user.setdefault("is_active", True)

    return users


def admin_set_user_role(actor_id, target_user_id, new_role):
    """Đổi quyền tài khoản; không cho tự hạ quyền của chính mình."""
    actor = _require_admin(actor_id)

    if new_role not in VALID_ROLES:
        raise ValueError("Vai trò không hợp lệ.")

    target = users_col.find_one({"user_id": target_user_id})
    if not target:
        raise ValueError("Không tìm thấy tài khoản.")

    if actor_id == target_user_id and new_role != "admin":
        raise ValueError("Không thể tự hạ quyền Admin của chính mình.")

    old_role = target.get("role", "student")
    if old_role == new_role:
        return False

    if old_role == "admin" and new_role != "admin":
        active_admin_count = users_col.count_documents({
            "role": "admin",
            "is_active": {"$ne": False},
        })
        if active_admin_count <= 1:
            raise ValueError("Không thể hạ quyền Admin hoạt động cuối cùng.")

    result = users_col.update_one(
        {"user_id": target_user_id, "role": old_role},
        {"$set": {"role": new_role}},
    )

    if result.modified_count:
        _write_admin_log(
            actor,
            "change_role",
            target_user_id,
            {"old_role": old_role, "new_role": new_role},
        )
        return True

    return False


def admin_set_user_active(actor_id, target_user_id, is_active):
    """Khóa hoặc mở khóa tài khoản."""
    actor = _require_admin(actor_id)
    is_active = bool(is_active)

    target = users_col.find_one({"user_id": target_user_id})
    if not target:
        raise ValueError("Không tìm thấy tài khoản.")

    if actor_id == target_user_id and not is_active:
        raise ValueError("Không thể tự khóa tài khoản Admin của mình.")

    old_active = target.get("is_active", True)
    if old_active == is_active:
        return False

    if target.get("role", "student") == "admin" and not is_active:
        active_admin_count = users_col.count_documents({
            "role": "admin",
            "is_active": {"$ne": False},
        })
        if active_admin_count <= 1:
            raise ValueError("Không thể khóa Admin hoạt động cuối cùng.")

    result = users_col.update_one(
        {"user_id": target_user_id},
        {"$set": {"is_active": is_active}},
    )

    if result.modified_count:
        _write_admin_log(
            actor,
            "activate_account" if is_active else "deactivate_account",
            target_user_id,
            {"old_is_active": old_active, "new_is_active": is_active},
        )
        return True

    return False


def admin_dashboard_stats(actor_id):
    """Các số liệu cơ bản cho trang tổng quan Admin."""
    _require_admin(actor_id)

    return {
        "total_users": users_col.count_documents({}),
        "active_users": users_col.count_documents({
            "is_active": {"$ne": False}
        }),
        "locked_users": users_col.count_documents({
            "is_active": False
        }),
        "students": users_col.count_documents({"role": "student"}),
        "teachers": users_col.count_documents({"role": "teacher"}),
        "admins": users_col.count_documents({
            "role": "admin",
            "is_active": {"$ne": False},
        }),
        "total_chats": chats_col.count_documents({}),
        "total_exams": exams_col.count_documents({}),
        "total_submissions": exam_submissions_col.count_documents({}),
    }


def admin_get_audit_logs(actor_id, limit=100):
    """Lấy nhật ký mới nhất; chỉ Admin đang hoạt động được truy cập."""
    _require_admin(actor_id)

    limit = max(1, min(int(limit), 500))

    logs = list(
        admin_audit_logs_col.find(
            {},
            {"_id": 0},
        )
        .sort("_id", -1)
        .limit(limit)
    )
    return logs


# =========================================================
# CHATS
# =========================================================

def create_chat(chat_id, user_id, title="Cuộc trò chuyện mới"):
    chats_col.insert_one({
        "chat_id": chat_id,
        "user_id": user_id,
        "title": title,
    })


def update_chat_title(chat_id, title):
    chats_col.update_one(
        {"chat_id": chat_id},
        {"$set": {"title": title}},
    )


def add_message(chat_id, role, content):
    messages_col.insert_one({
        "chat_id": chat_id,
        "role": role,
        "content": content,
        "timestamp": now_iso(),
    })


def get_all_chats(user_id):
    results = chats_col.find({"user_id": user_id}).sort("_id", -1)
    return [(c["chat_id"], c["title"]) for c in results]


def get_messages(chat_id):
    results = messages_col.find({"chat_id": chat_id}).sort("_id", 1)
    return [
        {"role": m["role"], "content": m["content"]}
        for m in results
    ]


# =========================================================
# EXAMS
# =========================================================

def create_exam(exam_id, teacher_id, title, questions):
    exams_col.insert_one({
        "exam_id": exam_id,
        "teacher_id": teacher_id,
        "title": title,
        "questions": questions,
        "created_at": now_iso(),
    })


def get_all_exams():
    return list(exams_col.find().sort("_id", -1))


def get_exam_by_id(exam_id):
    return exams_col.find_one({"exam_id": exam_id})


def start_exam_attempt(exam_id, user_id):
    """Ghi thời điểm bắt đầu bài (chỉ lần đầu, gọi lại không reset đồng hồ). Trả về chuỗi ISO."""
    try:
        exam_attempts_col.insert_one({"exam_id": exam_id, "user_id": user_id, "started_at": now_iso()})
    except DuplicateKeyError:
        pass
    doc = exam_attempts_col.find_one({"exam_id": exam_id, "user_id": user_id}, {"_id": 0})
    return doc["started_at"] if doc else now_iso()


def get_exam_attempt(exam_id, user_id):
    doc = exam_attempts_col.find_one({"exam_id": exam_id, "user_id": user_id}, {"_id": 0})
    return doc["started_at"] if doc else None


def submit_exam(exam_id, student_id, answers, score, total, leaves=0):
    exam_submissions_col.insert_one({
        "exam_id": exam_id,
        "student_id": student_id,
        "answers": answers,
        "score": score,
        "total": total,
        "leaves": leaves,
        "submitted_at": now_iso(),
    })


# =========================================================
# QUIZ RESULTS / KNOWLEDGE GAP
# =========================================================

def save_quiz_result(user_id, topic, question, is_correct):
    quiz_results_col.insert_one({
        "user_id": user_id,
        "topic": topic,
        "question": question,
        "is_correct": is_correct,
        "timestamp": now_iso(),
    })


def get_weak_topics(user_id, min_wrong=2):
    pipeline = [
        {"$match": {
            "user_id": user_id,
            "is_correct": False,
            "topic": {"$type": "string"},
        }},
        {"$group": {
            "_id": "$topic",
            "wrong_count": {"$sum": 1},
        }},
        {"$match": {"wrong_count": {"$gte": min_wrong}}},
        {"$sort": {"wrong_count": -1}},
    ]

    results = list(quiz_results_col.aggregate(pipeline))
    return [(r["_id"], r["wrong_count"]) for r in results]


def save_practice_result(user_id, result):
    """Kết quả một lượt luyện tập ở trang Luyện tập (khác với từng câu của bài kiểm tra)."""
    practice_results_col.insert_one({
        "user_id": user_id,
        "date": result.get("date") or datetime.now().strftime("%Y-%m-%d %H:%M"),
        "score": int(result.get("score", 0)),
        "total": int(result.get("total", 0)),
        "accuracy": float(result.get("accuracy", 0)),
        "source": result.get("source", "sample_quiz"),
        "created_at": now_iso(),
    })


def get_practice_results(user_id, limit=100):
    """Lấy các lượt luyện tập, cũ -> mới.

    Gộp cả bản ghi cũ từng được lưu nhầm vào quiz_results (có score/total
    nhưng không có topic) để người dùng không mất lịch sử.
    """
    legacy = list(
        quiz_results_col.find({
            "user_id": user_id,
            "score": {"$exists": True},
            "total": {"$exists": True},
        }, {"_id": 0}).sort("_id", -1).limit(limit)
    )
    current = list(
        practice_results_col.find({"user_id": user_id}, {"_id": 0})
        .sort("_id", -1).limit(limit)
    )
    merged = list(reversed(legacy)) + list(reversed(current))
    return merged[-limit:]


def get_topic_stats(user_id):
    """Tổng số câu và số câu đúng theo từng chủ đề."""
    pipeline = [
        # Chỉ tính bản ghi từng câu hỏi (có topic + is_correct).
        {"$match": {
            "user_id": user_id,
            "topic": {"$type": "string"},
            "is_correct": {"$type": "bool"},
        }},
        {"$group": {
            "_id": "$topic",
            "total": {"$sum": 1},
            "correct": {
                "$sum": {"$cond": ["$is_correct", 1, 0]}
            },
        }},
        {"$sort": {"total": -1}},
    ]

    return [
        {
            "topic": r["_id"],
            "total": r["total"],
            "correct": r["correct"],
        }
        for r in quiz_results_col.aggregate(pipeline)
    ]
