"""Gợi ý video YouTube khi tài liệu không có câu trả lời."""
import re
from typing import Any, Optional

from backend.config import settings


def parse_duration(iso: str) -> Optional[int]:
    """"PT1H2M3S" -> 3723 giây. Sai định dạng -> None."""
    match = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(iso or ""))
    if not match or not any(match.groups()):
        return None
    days, hours, minutes, seconds = (int(x or 0) for x in match.groups())
    return ((days * 24 + hours) * 60 + minutes) * 60 + seconds


def search_videos(query: str, max_results: int = 3) -> list[dict[str, Any]]:
    """[{video_id, title, url, channel_id, channel_title, duration_seconds}].

    Ném exception nếu thiếu khóa API hoặc gọi API lỗi.
    """
    if not settings.youtube_api_key:
        raise RuntimeError("Chưa cấu hình YOUTUBE_API_KEY")
    from googleapiclient.discovery import build

    youtube = build("youtube", "v3", developerKey=settings.youtube_api_key, cache_discovery=False)
    found = youtube.search().list(q=query, part="snippet", type="video", maxResults=max_results).execute()
    videos = []
    for item in found.get("items", []):
        video_id = item.get("id", {}).get("videoId")
        if not video_id:
            continue
        snippet = item.get("snippet", {})
        videos.append({
            "video_id": video_id,
            "title": snippet.get("title", ""),
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "channel_id": snippet.get("channelId"),
            "channel_title": snippet.get("channelTitle", ""),
            "duration_seconds": None,
        })

    # Thời lượng (để giới hạn video quá dài khi tạo ghi chú). Lỗi ở bước này không làm mất gợi ý.
    if videos:
        try:
            details = youtube.videos().list(part="contentDetails", id=",".join(v["video_id"] for v in videos)).execute()
            durations = {d["id"]: parse_duration(d["contentDetails"]["duration"]) for d in details.get("items", [])}
            for video in videos:
                video["duration_seconds"] = durations.get(video["video_id"])
        except Exception:  # noqa: BLE001
            pass
    return videos
