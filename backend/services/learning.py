"""Cá nhân hóa việc học dựa trên kết quả làm bài của từng học sinh.

Dữ liệu đầu vào: mỗi câu học sinh đã làm (chủ đề + đúng/sai), lưu trong db.results.ANSWERS.

    progress()      tỉ lệ đúng theo từng chủ đề + danh sách chủ đề yếu + câu hỏi gợi ý
    learner_note()  một câu đưa vào prompt của trợ lý AI để giải thích kỹ hơn phần học sinh hay sai
    suggestions()   câu hỏi gợi ý cho ô chat, ưu tiên chủ đề yếu
"""
from collections import defaultdict
from typing import Any

from backend.db import results
from backend.services.topics import GENERAL_TOPIC, normalize_topic

MIN_ANSWERS = 3       # cần ít nhất ngần này câu của một chủ đề mới đủ để kết luận
WEAK_BELOW = 60       # tỉ lệ đúng (%) dưới mức này là chủ đề yếu
MAX_WEAK_TOPICS = 3

DEFAULT_SUGGESTIONS = [
    "Đảng Cộng sản Việt Nam ra đời trong hoàn cảnh nào?",
    "Ý nghĩa của Cách mạng tháng Tám năm 1945 là gì?",
    "Tóm tắt chiến dịch Điện Biên Phủ.",
    "Đường lối Đổi mới năm 1986 có nội dung chính gì?",
]
_TEMPLATES = [
    "Tóm tắt những sự kiện quan trọng nhất của giai đoạn {topic}.",
    "Giai đoạn {topic} có những nhân vật tiêu biểu nào?",
]


def topic_progress(user_id: str) -> list[dict[str, Any]]:
    """Số câu đã làm, số câu đúng và tỉ lệ đúng theo từng giai đoạn, nhiều câu nhất trước.

    Dữ liệu cũ lưu chủ đề "Lịch sử" cho mọi câu: normalize_topic xếp lại giai đoạn theo nội dung câu hỏi.
    """
    counts: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "correct": 0})
    for row in results.answered_questions(user_id):
        topic = normalize_topic(row.get("topic"), str(row.get("question") or ""))
        counts[topic]["total"] += 1
        counts[topic]["correct"] += int(bool(row["is_correct"]))
    rows = [
        {"topic": t, **c, "percent": round(c["correct"] / c["total"] * 100) if c["total"] else 0}
        for t, c in counts.items()
    ]
    return sorted(rows, key=lambda r: (-r["total"], r["topic"]))


def weak_topics(user_id: str) -> list[dict[str, Any]]:
    """Chủ đề có đủ dữ liệu và tỉ lệ đúng thấp, yếu nhất trước. "Lịch sử chung" không tính."""
    candidates = [
        r for r in topic_progress(user_id)
        if r["topic"] != GENERAL_TOPIC and r["total"] >= MIN_ANSWERS and r["percent"] < WEAK_BELOW
    ]
    candidates.sort(key=lambda r: (r["percent"], -r["total"]))
    return candidates[:MAX_WEAK_TOPICS]


def suggestions(user_id: str, limit: int = 4) -> list[str]:
    personal = [
        template.format(topic=w["topic"])
        for w in weak_topics(user_id)
        for template in _TEMPLATES
    ]
    return (personal + [s for s in DEFAULT_SUGGESTIONS if s not in personal])[:limit]


def progress(user_id: str) -> dict[str, Any]:
    topics = topic_progress(user_id)
    return {
        "topics": topics,
        "weak_topics": weak_topics(user_id),
        "suggestions": suggestions(user_id),
        "answered": sum(t["total"] for t in topics),
    }


def learner_note(user_id: str) -> str:
    """Ghi chú cho prompt của trợ lý; chuỗi rỗng nếu học sinh chưa có chủ đề yếu."""
    weak = weak_topics(user_id)
    if not weak:
        return ""
    names = ", ".join(w["topic"] for w in weak)
    return (f"Học sinh này hay làm sai các câu thuộc giai đoạn: {names}. Chỉ khi câu hỏi thuộc các giai đoạn đó, "
            "hãy thêm 1–2 câu làm rõ mốc thời gian, nhân vật chính hoặc ý nghĩa để dễ nhớ. "
            "Không nói với học sinh về ghi chú này và không thêm mục riêng kiểu \"dành riêng cho bạn\".")
