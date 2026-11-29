"""Xử lý thời gian dùng chung.

Quy ước của dự án: mọi mốc thời gian lưu trong MongoDB là chuỗi ISO 8601 theo giờ UTC
(ví dụ "2026-11-29T07:10:00+00:00"). Thống kê theo ngày thì quy về giờ Việt Nam.
"""
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

VN_TZ = timezone(timedelta(hours=7))


def now() -> datetime:
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return now().isoformat()


def today_vn() -> date:
    return datetime.now(VN_TZ).date()


def parse_iso(raw: Any) -> Optional[datetime]:
    """Chuỗi ISO -> datetime có múi giờ (thiếu múi giờ thì coi là UTC). Sai định dạng -> None."""
    if not raw:
        return None
    try:
        value = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def to_utc_iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


def is_past(raw: Any) -> bool:
    """Mốc thời gian đã qua chưa. Không có / sai định dạng -> False (không giới hạn)."""
    moment = parse_iso(raw)
    return moment is not None and now() > moment


def vn_day(raw: Any) -> Optional[str]:
    """Ngày "YYYY-MM-DD" theo giờ Việt Nam của một mốc thời gian."""
    text = str(raw or "")
    if len(text) < 10:
        return None
    moment = parse_iso(text)
    if moment is None:
        return text[:10]
    return moment.astimezone(VN_TZ).date().isoformat()


def created_at(doc: dict[str, Any]) -> Optional[str]:
    """Thời điểm tạo của một bản ghi: trường created_at, hoặc suy ra từ ObjectId của Mongo."""
    if doc.get("created_at"):
        return str(doc["created_at"])
    try:
        return doc["_id"].generation_time.isoformat()
    except (KeyError, AttributeError):
        return None
