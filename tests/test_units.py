"""Test các hàm thuần (không cần HTTP): bảo mật, NLU, chủ đề, chấm bài, quy tắc bài, nguồn trích dẫn."""
import hashlib
from datetime import timedelta

import pytest

from backend.errors import AppError
from backend.rag.answer import format_sources
from backend.rag.nlu import analyze_query, extract_time, find_aliases
from backend.security import issue_token, password_problems, read_token, verify_password
from backend.services import exam_rules
from backend.services.grading import answers_are_valid, grade, questions_of, student_view
from backend.services.topics import GENERAL_TOPIC, TOPICS, guess_topic, normalize_topic
from backend.utils.time import now, to_utc_iso


# ============================================================ bảo mật
def test_password_rules():
    assert password_problems("Matkhau123") == []
    assert len(password_problems("abc")) == 3


def test_legacy_sha256_password_is_accepted_and_upgraded():
    legacy = hashlib.sha256(b"Matkhau123").hexdigest()
    ok, new_hash = verify_password("Matkhau123", legacy)
    assert ok and new_hash.startswith("$argon2")
    assert verify_password("sai", legacy) == (False, None)


def test_token_roundtrip_and_tampering():
    token = issue_token("u1")
    assert read_token(token) == "u1"
    assert read_token(token + "x") is None


# ============================================================ NLU
def test_time_extraction():
    assert extract_time("Chiến thắng năm 938").years == [938]
    assert extract_time("thế kỷ XIII").ranges == [(1201, 1300)]
    assert extract_time("1000 năm Thăng Long").durations == [1000]
    assert extract_time("ngày 2/9/1945").years == [1945]
    assert extract_time("những năm 1930").ranges == [(1930, 1939)]


def test_aliases_work_without_diacritics():
    assert [g.canonical for g in find_aliases("quang trung la ai")] == ["Nguyễn Huệ"]
    assert "Quang Trung" in analyze_query("Nguyễn Huệ đánh quân Thanh").expanded


def test_sources_are_grouped_by_file_with_page_ranges():
    metas = [{"source": "D:\\x\\gt.pdf", "page": p} for p in (0, 1, 2, 6)] + [{"source": "b.pdf", "page": 3}, {}]
    assert format_sources(metas) == ["gt.pdf (trang 1–3, 7)", "b.pdf (trang 4)"]


# ============================================================ chủ đề
@pytest.mark.parametrize("question, answer, expected", [
    ("Ai lãnh đạo kháng chiến chống quân Nguyên Mông?", "Trần Hưng Đạo", "Nhà Trần"),
    ("Chiến thắng Bạch Đằng diễn ra năm nào?", "938", "Bắc thuộc"),
    ("Trận Bạch Đằng năm 1288 do ai chỉ huy?", "", "Nhà Trần"),
    ("Chiến dịch Điện Biên Phủ kết thúc ngày nào?", "7/5/1954", "Kháng chiến chống Pháp"),
    ("Đại hội VI đề ra đường lối gì?", "Đổi mới", "Việt Nam từ 1976 đến nay"),
    ("Câu hỏi không có mốc nào?", "Đáp án", GENERAL_TOPIC),
])
def test_guess_topic(question, answer, expected):
    assert guess_topic(question, answer) == expected


def test_legacy_topic_is_reguessed_but_valid_topic_is_kept():
    assert normalize_topic("Lịch sử", "Quang Trung đại phá quân Thanh năm nào?") == "Tây Sơn"
    assert normalize_topic("Nhà Lý", "câu bất kỳ") == "Nhà Lý"
    assert set(TOPICS) >= {"Nhà Lý", GENERAL_TOPIC}


# ============================================================ chấm bài
def _exam(mode=None):
    return {"exam_id": "e1", "title": "Bài 1", "mode": mode, "questions": [
        {"question": "Q1", "options": ["A. a", "B. b", "C. c"], "correct_answer": "C", "explanation": "vì c"},
        {"question": "Q2", "options": ["x", "y"], "correct_answer": "A"},
        {"question": "lỗi", "options": ["chỉ một"], "correct_answer": "A"},
    ]}


def test_student_view_never_contains_answers():
    view = student_view(_exam())
    assert view["mode"] == "practice"
    assert view["questions"] == [{"title": "Q1", "options": ["a", "b", "c"]}, {"title": "Q2", "options": ["x", "y"]}]
    assert student_view(_exam("test"))["category"] == "Bài kiểm tra"
    assert student_view({"exam_id": "x", "questions": []}) is None


def test_grade_counts_blank_as_wrong():
    questions = questions_of(_exam())
    score, review = grade(questions, [2, -1])
    assert score == 1
    assert review[0] == {"picked": 2, "correct": True, "correct_answer": 2, "explanation": "vì c"}
    assert review[1]["correct"] is False
    assert answers_are_valid(questions, [2, -1])
    assert not answers_are_valid(questions, [3, 0])
    assert not answers_are_valid(questions, [0])


# ============================================================ quy tắc bài
def test_deadline_rules():
    future = to_utc_iso(now() + timedelta(days=1))
    past = to_utc_iso(now() - timedelta(days=1))
    assert exam_rules.check_deadline(future) == future
    assert exam_rules.check_deadline(None) is None
    with pytest.raises(AppError):
        exam_rules.check_deadline(past)
    with pytest.raises(AppError):
        exam_rules.check_deadline("không phải ngày")
    assert exam_rules.check_deadline(past, previous=past) == past  # giữ nguyên hạn cũ thì được


def test_test_mode_requires_duration():
    assert exam_rules.check_duration(None, "practice") is None
    assert exam_rules.check_duration(15, "test") == 15
    with pytest.raises(AppError):
        exam_rules.check_duration(None, "test")
    with pytest.raises(AppError):
        exam_rules.check_duration(301, "practice")


def test_build_questions_validates_and_keeps_topic_of_unchanged_question():
    previous = [{"question": "Q1", "topic": "Nhà Lý"}]
    stored = exam_rules.build_questions([
        {"title": "Q1", "options": ["a", "b"], "answer": 1},
        {"title": "Lý Công Uẩn dời đô năm nào?", "options": ["1010", "1009"], "answer": 0},
    ], previous=previous)
    assert stored[0]["correct_answer"] == "B" and stored[0]["topic"] == "Nhà Lý"
    assert stored[1]["topic"] == "Nhà Lý"
    with pytest.raises(AppError, match="Câu 1"):
        exam_rules.build_questions([{"title": "Q", "options": ["a", ""], "answer": 0}])
    with pytest.raises(AppError, match="đáp án đúng"):
        exam_rules.build_questions([{"title": "Q", "options": ["a", "b"], "answer": 5}])


# ============================================================ giới hạn tốc độ embedding
def test_rate_limiter_waits_when_the_minute_is_full():
    from backend.rag.store import RateLimiter

    now = [0.0]
    slept = []

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds

    limiter = RateLimiter(100, clock=lambda: now[0], sleep=sleep)
    limiter.acquire(60)
    limiter.acquire(40)
    assert slept == []          # vừa đủ 100 đoạn trong phút đầu
    limiter.acquire(20)
    assert slept == [60]        # phải chờ sang phút sau


def test_throttled_embeddings_split_batches_and_retry_on_quota():
    from backend.rag.store import ThrottledEmbeddings

    calls = []

    class Inner:
        failed = False

        def embed_documents(self, texts):
            calls.append(len(texts))
            if len(calls) == 2 and not Inner.failed:
                Inner.failed = True
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return [[0.0] for _ in texts]

    waits = []
    emb = ThrottledEmbeddings(Inner(), per_minute=1000, sleep=waits.append)
    assert len(emb.embed_documents(["x"] * 45)) == 45
    assert calls == [20, 20, 20, 5]    # lô 45 đoạn -> 20 + 20 (lỗi, thử lại) + 5
    assert waits == [60]


def test_daily_quota_is_not_retried():
    import pytest

    from backend.rag.store import DailyQuotaExceeded, ThrottledEmbeddings

    class Inner:
        calls = 0

        def embed_documents(self, texts):
            Inner.calls += 1
            raise RuntimeError("429 RESOURCE_EXHAUSTED EmbedContentRequestsPerDayPerProjectPerModel-FreeTier")

    waits = []
    with pytest.raises(DailyQuotaExceeded, match="15:00"):
        ThrottledEmbeddings(Inner(), per_minute=1000, sleep=waits.append).embed_documents(["x"])
    assert Inner.calls == 1 and waits == []  # không chờ, không gọi lại
