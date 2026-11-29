"""Test API làm bài: chấm ở server, giữ giờ, nộp một lần, chủ đề yếu."""
from datetime import timedelta

import pytest

from backend.db import exams
from backend.db.mongo import ANSWERS, EXAM_ATTEMPTS, EXAM_SUBMISSIONS, SCORES
from backend.utils.time import now, to_utc_iso

QUESTIONS = [
    {"question": "Ai chỉ huy kháng chiến chống Nguyên Mông?", "options": ["Lê Lợi", "Trần Hưng Đạo"],
     "correct_answer": "B", "explanation": "Trần Hưng Đạo", "topic": "Nhà Trần"},
    {"question": "Lê Lợi khởi nghĩa ở đâu?", "options": ["Lam Sơn", "Hoa Lư"], "correct_answer": "A", "topic": "Lịch sử"},
]


@pytest.fixture
def teacher(make_user):
    return make_user("teacher")


@pytest.fixture
def student(make_user):
    return make_user("student")


def new_exam(teacher, mode="practice", duration=None, deadline=None):
    return exams.create_exam(teacher[0], "Bài 1", mode, deadline, duration, [dict(q) for q in QUESTIONS])


def test_quiz_list_never_contains_answers(client, teacher, student):
    new_exam(teacher)
    quiz = client.get("/api/quizzes", headers=student[1]).json()[0]
    assert "answer" not in str(quiz) and "explanation" not in str(quiz)
    assert quiz["questions"][0]["options"] == ["Lê Lợi", "Trần Hưng Đạo"]


def test_submit_is_graded_on_server_and_saves_topics(client, teacher, student, fake_db):
    eid = new_exam(teacher)
    res = client.post(f"/api/quizzes/{eid}/submit", json={"answers": [1, 1]}, headers=student[1]).json()
    assert (res["score"], res["total"]) == (1, 2)
    assert res["review"][0]["correct"] is True and res["review"][1]["correct_answer"] == 0
    topics = {r["topic"] for r in fake_db[ANSWERS].find()}
    assert topics == {"Nhà Trần", "Nhà Lê – Mạc – Trịnh Nguyễn"}  # câu cũ "Lịch sử" được đoán lại
    assert client.get("/api/quizzes", headers=student[1]).json() == []  # đã làm thì không hiện nữa


def test_second_submission_gets_409_and_writes_nothing(client, teacher, student, fake_db):
    eid = new_exam(teacher)
    client.post(f"/api/quizzes/{eid}/submit", json={"answers": [1, 0]}, headers=student[1])
    again = client.post(f"/api/quizzes/{eid}/submit", json={"answers": [0, 0]}, headers=student[1])
    assert again.status_code == 409
    assert fake_db[SCORES].count_documents({}) == 1 and fake_db[ANSWERS].count_documents({}) == 2


def test_invalid_answers_are_rejected_before_any_write(client, teacher, student, fake_db):
    eid = new_exam(teacher)
    assert client.post(f"/api/quizzes/{eid}/submit", json={"answers": [5, 0]}, headers=student[1]).status_code == 422
    assert client.post(f"/api/quizzes/{eid}/submit", json={"answers": [0]}, headers=student[1]).status_code == 422
    assert client.post(f"/api/quizzes/{eid}/submit", json={"answers": [0, 0], "leaves": -1},
                       headers=student[1]).status_code == 422
    assert fake_db[SCORES].count_documents({}) == 0


def test_test_mode_requires_start_and_server_keeps_the_clock(client, teacher, student, fake_db):
    eid = new_exam(teacher, mode="test", duration=10)
    assert client.post(f"/api/quizzes/{eid}/submit", json={"answers": [1, 0]}, headers=student[1]).status_code == 403

    first = client.post(f"/api/quizzes/{eid}/start", headers=student[1]).json()["remaining_seconds"]
    assert 590 <= first <= 600
    # Tải lại trang: đồng hồ không đặt lại.
    fake_db[EXAM_ATTEMPTS].update_one({}, {"$set": {"started_at": to_utc_iso(now() - timedelta(minutes=4))}})
    assert client.post(f"/api/quizzes/{eid}/start", headers=student[1]).json()["remaining_seconds"] <= 360

    fake_db[EXAM_ATTEMPTS].update_one({}, {"$set": {"started_at": to_utc_iso(now() - timedelta(minutes=11))}})
    late = client.post(f"/api/quizzes/{eid}/submit", json={"answers": [1, 0], "leaves": 2}, headers=student[1])
    assert late.status_code == 403


def test_leaves_are_recorded_only_for_test_mode(client, teacher, student, fake_db):
    test_id = new_exam(teacher, mode="test", duration=10)
    practice_id = new_exam(teacher)
    client.post(f"/api/quizzes/{test_id}/start", headers=student[1])
    client.post(f"/api/quizzes/{test_id}/submit", json={"answers": [1, 0], "leaves": 2}, headers=student[1])
    client.post(f"/api/quizzes/{practice_id}/submit", json={"answers": [1, 0], "leaves": 2}, headers=student[1])
    leaves = {r["exam_id"]: r["leaves"] for r in fake_db[EXAM_SUBMISSIONS].find()}
    assert leaves == {test_id: 2, practice_id: 0}


def test_practice_start_has_no_server_timer(client, teacher, student):
    eid = new_exam(teacher)
    assert client.post(f"/api/quizzes/{eid}/start", headers=student[1]).json() == {"remaining_seconds": None}


def test_expired_deadline_blocks_start_and_submit(client, teacher, student, fake_db):
    eid = new_exam(teacher, deadline=to_utc_iso(now() + timedelta(hours=1)))
    fake_db["exams"].update_one({}, {"$set": {"deadline": to_utc_iso(now() - timedelta(minutes=1))}})
    assert client.post(f"/api/quizzes/{eid}/start", headers=student[1]).status_code == 403
    assert client.post(f"/api/quizzes/{eid}/submit", json={"answers": [1, 0]}, headers=student[1]).status_code == 403


def test_assignments_show_done_flag(client, teacher, student):
    eid = new_exam(teacher)
    client.post(f"/api/quizzes/{eid}/submit", json={"answers": [1, 0]}, headers=student[1])
    rows = client.get("/api/assignments", headers=student[1]).json()
    assert rows[0]["quiz_id"] == f"exam:{eid}" and rows[0]["done"] is True


def test_progress_reports_weak_topics_and_personal_suggestions(client, student):
    items = [{"question": "Trần Hưng Đạo đánh quân Nguyên Mông năm nào?", "correct": False}] * 4
    items += [{"question": "Lý Công Uẩn dời đô năm nào?", "correct": True}] * 3
    res = client.post("/api/results", json={"title": "Luyện tập", "score": 3, "total": 7, "items": items},
                      headers=student[1])
    assert res.status_code == 200

    progress = client.get("/api/me/progress", headers=student[1]).json()
    assert [w["topic"] for w in progress["weak_topics"]] == ["Nhà Trần"]
    assert progress["answered"] == 7
    assert "Nhà Trần" in progress["suggestions"][0]
    assert client.get("/api/chat/suggestions", headers=student[1]).json()[0] == progress["suggestions"][0]


def test_practice_result_score_cannot_exceed_total(client, student):
    assert client.post("/api/results", json={"title": "x", "score": 5, "total": 3},
                       headers=student[1]).status_code == 422


def test_login_and_register(client):
    reg = client.post("/api/auth/register", json={"name": "An", "email": "AN@x.com", "password": "Matkhau123"})
    assert reg.status_code == 200 and reg.json()["user"]["role"] == "student"
    assert client.post("/api/auth/register", json={"name": "An", "email": "an@x.com",
                                                   "password": "Matkhau123"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "an@x.com", "password": "sai"}).status_code == 401
    token = client.post("/api/auth/login", json={"email": "an@x.com", "password": "Matkhau123"}).json()["token"]
    assert client.get("/api/me", headers={"Authorization": "Bearer " + token}).json()["name"] == "An"


def test_login_is_rate_limited_per_email(client, monkeypatch):
    from backend.config import settings

    monkeypatch.setattr(settings, "rate_limit_disabled", False)
    codes = [client.post("/api/auth/login", json={"email": "a@x.com", "password": "x"}).status_code for _ in range(9)]
    assert codes[:8] == [401] * 8 and codes[8] == 429
    assert client.post("/api/auth/login", json={"email": "b@x.com", "password": "x"}).status_code == 401


def test_locked_account_is_rejected_immediately(client, student, fake_db):
    fake_db["users"].update_one({"user_id": student[0]}, {"$set": {"is_active": False}})
    assert client.get("/api/me", headers=student[1]).status_code == 401


def test_legacy_topic_labels_are_regrouped_in_progress(client, student, fake_db):
    """Bài cũ lưu chủ đề "Lịch sử" cho mọi câu: không được hiện "Lịch sử" như một giai đoạn yếu."""
    fake_db[ANSWERS].insert_many([
        {"user_id": student[0], "topic": "Lịch sử", "question": "Trần Hưng Đạo đánh quân Nguyên Mông năm nào?",
         "is_correct": False} for _ in range(3)
    ])
    progress = client.get("/api/me/progress", headers=student[1]).json()
    assert [t["topic"] for t in progress["topics"]] == ["Nhà Trần"]
    assert all("Lịch sử có" not in q for q in progress["suggestions"])


def test_legacy_chats_without_dates_still_list(client, student, fake_db):
    from bson import ObjectId

    fake_db["chats"].insert_one({"_id": ObjectId(), "chat_id": "old1", "user_id": student[0],
                                 "title": "Cuộc trò chuyện mới"})
    rows = client.get("/api/chats", headers=student[1]).json()
    assert rows[0]["chat_id"] == "old1" and rows[0]["updated_at"].startswith("20")
