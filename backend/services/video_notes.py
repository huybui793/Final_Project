"""Biến video YouTube thành tư liệu cho trợ lý AI, với 3 mức tin cậy.

Luồng:
    1. Trợ lý gợi ý video (tài liệu chưa có câu trả lời). Học sinh bấm "Học từ video này".
    2. request(): kiểm tra video đúng là đã được gợi ý cho học sinh đó, không quá dài,
       rồi đưa vào hàng đợi (Gemini chỉ xem mỗi video MỘT lần, dù nhiều người yêu cầu).
    3. _process() chạy nền: Gemini xem video -> ghi chú (dữ kiện + phút:giây) -> nạp vào Chroma.
         - kênh tin cậy      -> scope "video", trạng thái approved: mọi người dùng được ngay
         - kênh khác         -> scope "video_pending", trạng thái pending: CHỈ người yêu cầu dùng được,
                                câu trả lời ghi rõ "chưa kiểm duyệt"
    4. Giáo viên duyệt (approve, có thể sửa ghi chú) -> lên kho chung cho mọi người,
       hoặc từ chối (reject, kèm lý do) -> gỡ khỏi kho, báo cho người đã yêu cầu.
"""
import logging
import re
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Optional

from backend.db import gaps, video_notes
from backend.errors import AppError, Conflict, NotFound
from backend.rag import llm, store
from backend.rag.scope import VIDEO_PENDING_SCOPE, VIDEO_SCOPE
from backend.services.realtime import hub
from backend.services.topics import TOPICS, normalize_topic
from backend.utils.time import now_iso

log = logging.getLogger(__name__)

MAX_VIDEO_MINUTES = 30   # video dài hơn tốn nhiều hạn mức Gemini -> không xử lý
MAX_POINTS = 40
TARGET_POINTS = "15–30"
CHARS_PER_DOCUMENT = 1200
NOT_HISTORY = "Video này không phải nội dung lịch sử nên không tạo được ghi chú."
TIME_RE = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?$")

NOTE_PROMPT = """Bạn là trợ lý môn Lịch sử. Hãy xem video và ghi chép các DỮ KIỆN LỊCH SỬ mà video trình bày:
sự kiện, mốc thời gian, nhân vật, nguyên nhân, diễn biến, kết quả, ý nghĩa.

Quy tắc:
- Chỉ ghi điều video thực sự nói hoặc trình chiếu, không thêm kiến thức bên ngoài.
- Ghi bao quát TOÀN BỘ video từ đầu đến HẾT: ý cuối cùng phải thuộc phần cuối video.
- Khoảng {target} ý, tối đa {max_points} ý. Gộp các chi tiết nhỏ (tên phụ, số liệu lặt vặt) thành một ý;
  ưu tiên bối cảnh, nhân vật chính, diễn biến chính, KẾT QUẢ và Ý NGHĨA nếu video có nói.
- Mỗi ý một câu ngắn, đầy đủ chủ ngữ, kèm thời điểm xuất hiện trong video dạng "mm:ss", theo thứ tự thời gian.
- "topic" là MỘT giai đoạn, chọn đúng tên trong danh sách: {topics}.
- Nếu video không phải nội dung lịch sử, trả về "is_history": false và "points": [].

Chỉ trả về JSON đúng dạng:
{{"is_history": true, "topic": "Bắc thuộc", "summary": "2-3 câu tóm tắt", "points": [{{"time": "03:20", "text": "..."}}]}}"""


# ============================================================ chuyển đổi ghi chú
def clean_points(items: Any) -> list[dict[str, str]]:
    points = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        text = " ".join(str(item.get("text") or "").split())
        time = str(item.get("time") or "").strip()
        if text:
            points.append({"time": time if TIME_RE.match(time) else "", "text": text[:500]})
    return points[:MAX_POINTS]


def points_to_text(points: list[dict[str, str]]) -> str:
    """Dạng văn bản để giáo viên sửa: mỗi dòng "[03:20] nội dung"."""
    return "\n".join(f"[{p['time']}] {p['text']}" if p.get("time") else p["text"] for p in points)


def text_to_points(text: str) -> list[dict[str, str]]:
    points = []
    for line in str(text).splitlines():
        line = line.strip().lstrip("-•* ").strip()
        if not line:
            continue
        match = re.match(r"^\[(\d{1,2}:\d{2}(?::\d{2})?)\]\s*(.+)$", line)
        points.append({"time": match.group(1), "text": match.group(2)} if match else {"time": "", "text": line})
    return clean_points(points)


def seconds_of(time: str) -> int:
    seconds = 0
    for part in time.split(":"):
        seconds = seconds * 60 + int(part)
    return seconds


def build_documents(note: dict[str, Any], scope: str) -> list:
    """Ghi chú -> các Document để nạp vào kho (mỗi Document khoảng 1200 ký tự, nhớ phút bắt đầu)."""
    from langchain_core.documents import Document

    header = f"Video: {note['title']}"
    if note.get("summary"):
        header += f"\nTóm tắt: {note['summary']}"
    base = {
        "source": f"Video: {note['title']}", "source_type": "video", "video_id": note["video_id"],
        "url": note["url"], "scope": scope, "file_hash": f"video:{note['video_id']}",
    }
    documents, lines, start = [], [], ""
    for point in note["points"]:
        line = f"[{point['time']}] {point['text']}" if point["time"] else point["text"]
        if lines and len(header) + sum(len(x) + 1 for x in lines) + len(line) > CHARS_PER_DOCUMENT:
            documents.append(Document(page_content=header + "\n" + "\n".join(lines), metadata={**base, "start": start}))
            lines, start = [], ""
        lines.append(line)
        start = start or point["time"]
    if lines:
        documents.append(Document(page_content=header + "\n" + "\n".join(lines), metadata={**base, "start": start}))
    return documents


def public(note: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Thông tin ghi chú trả cho frontend (không lộ danh sách người yêu cầu)."""
    if not note:
        return None
    keys = ("video_id", "url", "title", "channel_title", "status", "topic", "summary", "points",
            "request_count", "review_note", "error", "updated_at")
    return {k: note.get(k) for k in keys}


def _notify(note: dict[str, Any], event_type: str) -> None:
    users = set(note.get("requested_by") or [])
    if users:
        hub.publish({"type": event_type, "video_id": note["video_id"], "title": note.get("title"),
                     "status": note.get("status"), "review_note": note.get("review_note")}, user_ids=users)


# ============================================================ xử lý nền
class VideoNoteJobs:
    def __init__(self) -> None:
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="video-notes")
        self._futures: list[Future] = []
        self._lock = threading.Lock()

    def submit(self, video_id: str) -> None:
        with self._lock:
            self._futures.append(self._executor.submit(process, video_id))

    def wait_all(self) -> None:
        """Chờ mọi tác vụ chạy xong (dùng trong test)."""
        with self._lock:
            futures, self._futures = self._futures, []
        for future in futures:
            future.result()


jobs = VideoNoteJobs()


def _warn_if_incomplete(note: dict[str, Any], points: list[dict[str, str]]) -> None:
    """Ghi log nếu ghi chú dừng quá sớm so với độ dài video (giáo viên nên bấm "Tạo lại")."""
    duration = note.get("duration_seconds") or 0
    times = [seconds_of(p["time"]) for p in points if p["time"]]
    if duration and times and max(times) < 0.7 * duration:
        log.warning("Ghi chú video %s chỉ tới %ss / %ss: có thể thiếu phần cuối", note["video_id"], max(times), duration)


def process(video_id: str) -> None:
    """Gemini xem video -> ghi chú -> nạp vào kho với mức tin cậy phù hợp."""
    note = video_notes.get(video_id)
    if not note:
        return
    try:
        prompt = NOTE_PROMPT.format(max_points=MAX_POINTS, target=TARGET_POINTS, topics="; ".join(TOPICS))
        data = llm.generate_json_from_youtube(note["url"], prompt)
        if not isinstance(data, dict) or data.get("is_history") is False:
            video_notes.update(video_id, status="failed", error=NOT_HISTORY)
            _notify(video_notes.get(video_id), "video_failed")
            return
        points = clean_points(data.get("points"))
        if not points:
            raise ValueError("Gemini không trả về ý nào")

        summary = " ".join(str(data.get("summary") or "").split())[:600]
        _warn_if_incomplete(note, points)
        topic = normalize_topic(data.get("topic"), note["title"] + " " + summary)
        trusted = video_notes.is_trusted_channel(note.get("channel_id"))
        note.update(points=points, summary=summary)

        store.get_knowledge_base().add_documents(build_documents(note, VIDEO_SCOPE if trusted else VIDEO_PENDING_SCOPE))
        changes: dict[str, Any] = {"points": points, "summary": summary, "topic": topic, "error": None,
                                   "status": "approved" if trusted else "pending"}
        if trusted:
            changes.update(reviewed_by="kênh tin cậy", reviewed_at=now_iso())
        video_notes.update(video_id, **changes)
        if trusted:
            gaps.resolve_video(video_id)
        _notify(video_notes.get(video_id), "video_ready")
    except Exception:  # noqa: BLE001
        log.exception("Không tạo được ghi chú cho video %s", video_id)
        video_notes.update(video_id, status="failed",
                           error="Chưa tạo được ghi chú (có thể do hết hạn mức API). Bạn có thể thử lại sau.")
        _notify(video_notes.get(video_id), "video_failed")


# ============================================================ thao tác của học sinh
def request(user_id: str, video_id: str) -> dict[str, Any]:
    """Học sinh bấm "Học từ video này". Trả về trạng thái ghi chú."""
    video = gaps.video_suggested_to(user_id, video_id)
    if not video:
        # Chỉ xử lý video trợ lý đã gợi ý cho chính người này: chặn gửi video tùy ý để tốn hạn mức.
        raise NotFound("Video này chưa được trợ lý gợi ý cho bạn.")

    note = video_notes.get(video_id)
    if note is None:
        minutes = (video.get("duration_seconds") or 0) / 60
        if minutes > MAX_VIDEO_MINUTES:
            raise AppError(f"Video dài hơn {MAX_VIDEO_MINUTES} phút nên chưa thể tạo ghi chú.")
        if video_notes.create(video, user_id):
            jobs.submit(video_id)
        else:  # người khác vừa yêu cầu cùng video
            video_notes.add_requester(video_id, user_id)
    elif note["status"] == "failed" and note.get("error") != NOT_HISTORY:
        video_notes.add_requester(video_id, user_id)
        video_notes.update(video_id, status="processing", error=None)
        jobs.submit(video_id)
    elif note["status"] != "rejected":
        video_notes.add_requester(video_id, user_id)
    return public(video_notes.get(video_id))


# ============================================================ thao tác của giáo viên
def _get_or_404(video_id: str) -> dict[str, Any]:
    note = video_notes.get(video_id)
    if not note:
        raise NotFound("Không tìm thấy ghi chú video.")
    return note


def approve(video_id: str, reviewer: dict[str, Any], points_text: Optional[str] = None) -> dict[str, Any]:
    """Duyệt ghi chú -> kho chung. Nếu giáo viên sửa nội dung thì nạp lại ghi chú đã sửa."""
    note = _get_or_404(video_id)
    if note["status"] != "pending":
        raise Conflict("Chỉ duyệt được ghi chú đang chờ duyệt.")
    kb = store.get_knowledge_base()
    changes: dict[str, Any] = {}
    edited = text_to_points(points_text) if points_text is not None else None
    if edited is not None and edited != note["points"]:
        if not edited:
            raise AppError("Ghi chú không được để trống.")
        kb.delete_video(video_id)
        kb.add_documents(build_documents({**note, "points": edited}, VIDEO_SCOPE))
        changes["points"] = edited
    else:
        kb.set_video_scope(video_id, VIDEO_SCOPE)  # chỉ đổi nhãn, không nhúng lại
    video_notes.update(video_id, status="approved", reviewed_by=str(reviewer.get("name") or reviewer["user_id"]),
                       reviewed_at=now_iso(), review_note="", **changes)
    gaps.resolve_video(video_id)
    note = video_notes.get(video_id)
    _notify(note, "video_approved")
    return public(note)


def regenerate(video_id: str) -> dict[str, Any]:
    """Giáo viên thấy ghi chú kém (thiếu, sai) -> xóa ghi chú cũ và cho Gemini xem lại video.

    Người đã yêu cầu vẫn được giữ; trong lúc tạo lại, ghi chú cũ không còn được dùng.
    """
    note = _get_or_404(video_id)
    if note["status"] not in ("pending", "failed"):
        raise Conflict("Chỉ tạo lại được ghi chú đang chờ duyệt hoặc bị lỗi.")
    store.get_knowledge_base().delete_video(video_id)
    video_notes.update(video_id, status="processing", points=[], summary="", error=None)
    jobs.submit(video_id)
    return public(video_notes.get(video_id))


def reject(video_id: str, reviewer: dict[str, Any], reason: str) -> dict[str, Any]:
    """Từ chối (kể cả ghi chú đã duyệt trước đó) -> gỡ khỏi kho, báo lý do cho người yêu cầu."""
    note = _get_or_404(video_id)
    if note["status"] not in ("pending", "approved"):
        raise Conflict("Ghi chú này không ở trạng thái có thể từ chối.")
    reason = " ".join(str(reason or "").split())
    if not reason:
        raise AppError("Hãy ghi lý do từ chối để học sinh biết.")
    store.get_knowledge_base().delete_video(video_id)
    video_notes.update(video_id, status="rejected", review_note=reason[:500],
                       reviewed_by=str(reviewer.get("name") or reviewer["user_id"]), reviewed_at=now_iso())
    note = video_notes.get(video_id)
    _notify(note, "video_rejected")
    return public(note)
