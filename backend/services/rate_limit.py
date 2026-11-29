"""Giới hạn tần suất đơn giản (cửa sổ trượt, lưu trong bộ nhớ của tiến trình).

Đủ để chặn dò mật khẩu và lạm dụng các API tốn tiền (LLM, embedding) khi chạy một tiến trình.
Nếu triển khai nhiều worker/máy chủ thì mỗi tiến trình đếm riêng; khi đó nên chuyển sang Redis.
Đặt RATE_LIMIT_DISABLED=1 để tắt (dùng khi chạy test).
"""
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException

from backend.config import settings

_lock = threading.Lock()
_hits: dict[str, deque] = defaultdict(deque)
_last_sweep = [0.0]  # danh sách 1 phần tử để sửa được trong hàm mà không cần global


def _sweep(now: float) -> None:
    """Dọn các khóa không còn hoạt động để bộ nhớ không phình ra."""
    if now - _last_sweep[0] < 300:
        return
    _last_sweep[0] = now
    for k in [k for k, q in _hits.items() if not q or now - q[-1] > 3600]:
        _hits.pop(k, None)


def check(key: str, limit: int, window: int, what: str = "thao tác này") -> None:
    """Cho phép tối đa `limit` lần trong `window` giây cho mỗi `key`, vượt thì trả 429."""
    if settings.rate_limit_disabled:
        return
    now = time.monotonic()
    with _lock:
        _sweep(now)
        q = _hits[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            wait = max(1, int(window - (now - q[0])))
            raise HTTPException(
                status_code=429,
                detail=f"Bạn {what} quá nhiều lần. Vui lòng thử lại sau {wait} giây.",
                headers={"Retry-After": str(wait)},
            )
        q.append(now)


def reset() -> None:
    with _lock:
        _hits.clear()
