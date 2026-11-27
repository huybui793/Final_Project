"""Thông báo thời gian thực qua Server-Sent Events (SSE)."""
import asyncio
import json
import threading
from typing import Any, Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse


class _Sub:
    def __init__(self, loop: asyncio.AbstractEventLoop, user_id: str, role: str):
        self.loop = loop
        self.user_id = user_id
        self.role = role
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=100)


class Hub:
    """Danh sách các kết nối đang mở. publish() gọi được từ mọi luồng."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subs: set[_Sub] = set()

    def subscribe(self, user_id: str, role: str) -> _Sub:
        sub = _Sub(asyncio.get_running_loop(), user_id, role)
        with self._lock:
            self._subs.add(sub)
        return sub

    def unsubscribe(self, sub: _Sub) -> None:
        with self._lock:
            self._subs.discard(sub)

    def publish(
        self,
        event: dict[str, Any],
        roles: Optional[set[str]] = None,
        user_ids: Optional[set[str]] = None,
    ) -> None:
        with self._lock:
            subs = list(self._subs)
        for s in subs:
            if roles is not None and s.role not in roles:
                continue
            if user_ids is not None and s.user_id not in user_ids:
                continue
            try:
                s.loop.call_soon_threadsafe(self._put, s.queue, event)
            except RuntimeError:
                pass  # vòng lặp sự kiện đã đóng

    @staticmethod
    def _put(queue: asyncio.Queue, event: dict[str, Any]) -> None:
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            pass


hub = Hub()


def build_router(current_user) -> APIRouter:
    router = APIRouter()

    @router.get("/api/events")
    async def events(request: Request, user: dict = Depends(current_user)):
        user_id = str(user["user_id"])
        role = str(user.get("role") or "student")

        async def stream():
            sub = hub.subscribe(user_id, role)
            try:
                yield "retry: 3000\n\n"
                yield "event: hello\ndata: {}\n\n"
                while True:
                    if await request.is_disconnected():
                        break
                    try:
                        ev = await asyncio.wait_for(sub.queue.get(), timeout=15)
                    except asyncio.TimeoutError:
                        yield ": ping\n\n"  # giữ kết nối, không bị ngắt vì im lặng
                        continue
                    data = json.dumps(ev, ensure_ascii=False)
                    yield f"event: {ev.get('type', 'message')}\ndata: {data}\n\n"
            finally:
                hub.unsubscribe(sub)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache, no-transform",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    return router