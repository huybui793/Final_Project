"""Nhật ký thao tác quản trị (ai làm gì, với tài khoản/bài nào, lúc nào)."""
import logging
from typing import Any, Optional

from backend.db.mongo import collection
from backend.utils.time import now_iso

AUDIT_LOGS = "admin_audit_logs"
log = logging.getLogger(__name__)


def write_audit_log(actor: dict[str, Any], action: str, target_user_id: Optional[str] = None,
                    details: Optional[dict[str, Any]] = None) -> None:
    """Lỗi ghi nhật ký không được làm hỏng thao tác chính."""
    try:
        collection(AUDIT_LOGS).insert_one({
            "actor_user_id": actor.get("user_id"),
            "actor_email": actor.get("email"),
            "action": action,
            "target_user_id": target_user_id,
            "details": details or {},
            "timestamp": now_iso(),
        })
    except Exception as exc:  # noqa: BLE001
        log.warning("Không ghi được nhật ký '%s': %s", action, exc)
