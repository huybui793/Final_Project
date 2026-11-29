"""GET /api/events: kết nối Server-Sent Events để nhận thông báo thời gian thực."""
import asyncio
import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from backend.db.users import role_of
from backend.deps import current_user
from backend.services.realtime import hub

router = APIRouter(prefix="/api")

PING_SECONDS = 15  # gửi dòng chú thích định kỳ để proxy không cắt kết nối vì im lặng


@router.get("/events")
async def events(request: Request, user: dict = Depends(current_user)):
    user_id, role = str(user["user_id"]), role_of(user)

    async def stream():
        sub = hub.subscribe(user_id, role)
        try:
            yield "retry: 3000\n\n"            # trình duyệt tự kết nối lại sau 3 giây nếu mất kết nối
            yield "event: hello\ndata: {}\n\n"
            while not await request.is_disconnected():
                try:
                    event = await asyncio.wait_for(sub.queue.get(), timeout=PING_SECONDS)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                data = json.dumps(event, ensure_ascii=False)
                yield f"event: {event.get('type', 'message')}\ndata: {data}\n\n"
        finally:
            hub.unsubscribe(sub)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache, no-transform",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    })
