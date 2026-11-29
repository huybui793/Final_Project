"""Thông báo thời gian thực qua Server-Sent Events (SSE).

Mỗi trình duyệt đang mở giữ một kết nối GET /api/events (xem routers/events.py),
tương ứng một hàng đợi trong Hub. Khi có sự kiện (giáo viên giao bài mới, sửa/xóa bài,
học sinh nộp bài), code gọi hub.publish(...) và sự kiện được đẩy vào hàng đợi của
đúng những người cần nhận (lọc theo vai trò hoặc user_id).

publish() gọi được từ mọi luồng: route đồng bộ của FastAPI chạy trong thread pool,
còn hàng đợi thuộc vòng lặp asyncio, nên phải chuyển qua call_soon_threadsafe.
"""
import asyncio
import threading
from typing import Any, Optional

QUEUE_SIZE = 100


class Subscriber:
    def __init__(self, loop: asyncio.AbstractEventLoop, user_id: str, role: str):
        self.loop = loop
        self.user_id = user_id
        self.role = role
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=QUEUE_SIZE)


class Hub:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: set[Subscriber] = set()

    def subscribe(self, user_id: str, role: str) -> Subscriber:
        sub = Subscriber(asyncio.get_running_loop(), user_id, role)
        with self._lock:
            self._subscribers.add(sub)
        return sub

    def unsubscribe(self, sub: Subscriber) -> None:
        with self._lock:
            self._subscribers.discard(sub)

    def publish(self, event: dict[str, Any], roles: Optional[set[str]] = None,
                user_ids: Optional[set[str]] = None) -> None:
        """Gửi sự kiện cho người có vai trò trong `roles` và/hoặc user_id trong `user_ids`."""
        with self._lock:
            targets = list(self._subscribers)
        for sub in targets:
            if roles is not None and sub.role not in roles:
                continue
            if user_ids is not None and sub.user_id not in user_ids:
                continue
            try:
                sub.loop.call_soon_threadsafe(self._put, sub.queue, event)
            except RuntimeError:
                pass  # vòng lặp sự kiện đã đóng (trình duyệt vừa ngắt kết nối)

    @staticmethod
    def _put(queue: asyncio.Queue, event: dict[str, Any]) -> None:
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            pass  # người nhận không đọc kịp: bỏ sự kiện thay vì làm đầy bộ nhớ


hub = Hub()
