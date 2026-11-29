"""Test API của giáo viên và admin."""
from datetime import timedelta

import pytest

from backend.db import exams
from backend.db.mongo import ANSWERS, CHATS, SCORES
from backend.services.realtime import hub
from backend.utils.time import now, to_utc_iso
from tests.conftest import doc

QUESTION = {"title": "Lý Công Uẩn dời đô năm nào?", "options": ["1010", "1009", "1225", "938"], "answer": 0}


@pytest.fixture
def teacher(make_user):
    return make_user("teacher")


@pytest.fixture
def admin(make_user):
    return make_user("admin")


def publish(client, headers, **extra):
    body = {"title": "Bài 1", "questions": [QUESTION], **extra}
    return client.post("/api/teacher/exams", json=body, headers=headers)


# ============================================================ giáo viên
def test_students_cannot_use_teacher_routes(client, make_user):
    _, student = make_user()
    assert publish(client, student).status_code == 403
    assert client.get("/api/manage/exams", headers=student).status_code == 403


def test_publish_stores_topic_and_notifies_students(client, teacher, monkeypatch):
    sent = []
    monkeypatch.setattr(hub, "publish", lambda event, **kw: sent.append((event["type"], kw)))
    assert publish(client, teacher[1]).json() == {"ok": True}
    stored = exams.list_exams()[0]
    assert stored["questions"][0]["topic"] == "Nhà Lý" and stored["questions"][0]["correct_answer"] == "A"
    assert sent == [("exam_published", {"roles": {"student"}})]
    assert client.get("/api/teacher/exams", headers=teacher[1]).json()[0]["question_count"] == 1


def test_publish_rules(client, teacher):
    past = to_utc_iso(now() - timedelta(days=1))
    assert publish(client, teacher[1], mode="test").status_code == 400  # thiếu thời gian
    assert publish(client, teacher[1], deadline=past).status_code == 400
    assert publish(client, teacher[1], mode="khác").status_code == 400
    assert publish(client, teacher[1], questions=[]).status_code == 400


def test_teacher_manages_only_own_exams(client, teacher, make_user):
    _, other = make_user("teacher")
    publish(client, teacher[1])
    eid = exams.list_exams()[0]["exam_id"]
    assert client.get(f"/api/manage/exams/{eid}", headers=other).status_code == 403
    assert client.get("/api/manage/exams", headers=other).json() == []
    detail = client.get(f"/api/manage/exams/{eid}", headers=teacher[1]).json()
    assert detail["questions"][0]["answer"] == 0


def test_removing_duration_from_test_exam_is_rejected_everywhere(client, teacher, admin):
    publish(client, teacher[1], mode="test", duration_minutes=15)
    eid = exams.list_exams()[0]["exam_id"]
    body = {"title": "Bài 1", "duration_minutes": None, "questions": [QUESTION]}
    assert client.put(f"/api/manage/exams/{eid}", json=body, headers=teacher[1]).status_code == 400
    # Lỗi cũ: admin bỏ được thời gian của bài kiểm tra -> bài không còn giới hạn giờ.
    res = client.patch(f"/api/admin/exams/{eid}", json={"clear_duration": True}, headers=admin[1])
    assert res.status_code == 400
    assert client.patch(f"/api/admin/exams/{eid}", json={"duration_minutes": 20}, headers=admin[1]).status_code == 200
    assert exams.get_exam(eid)["duration_minutes"] == 20


def test_edit_keeps_existing_deadline_and_delete_works(client, teacher):
    deadline = to_utc_iso(now() + timedelta(days=2))
    publish(client, teacher[1], deadline=deadline)
    eid = exams.list_exams()[0]["exam_id"]
    body = {"title": "Bài 1 (sửa)", "deadline": deadline, "questions": [QUESTION]}
    assert client.put(f"/api/manage/exams/{eid}", json=body, headers=teacher[1]).json() == {"ok": True}
    assert exams.get_exam(eid)["title"] == "Bài 1 (sửa)"
    assert client.delete(f"/api/manage/exams/{eid}", headers=teacher[1]).json() == {"ok": True}
    assert exams.get_exam(eid) is None


def test_generate_exam_from_pdf(client, teacher, llm, monkeypatch):
    from backend.services import exam_generation

    monkeypatch.setattr(exam_generation, "extract_pdf_text", lambda data: "Lịch sử " * 100)
    llm.text_reply = ('```json\n{"title": "Đề", "questions": [{"title": "Q?", "options": ["a","b","c","d"], '
                      '"answer": 2, "topic": "Nhà Trần"}, {"title": "lỗi", "options": ["a"], "answer": 0}]}\n```')
    res = client.post("/api/teacher/exams/generate", files={"file": ("a.pdf", b"%PDF", "application/pdf")},
                      headers=teacher[1]).json()
    assert res["title"] == "Đề" and len(res["questions"]) == 1 and res["questions"][0]["topic"] == "Nhà Trần"
    llm.fail = RuntimeError("quota")
    assert client.post("/api/teacher/exams/generate", files={"file": ("a.pdf", b"%PDF", "application/pdf")},
                       headers=teacher[1]).status_code == 502


# ============================================================ admin
def test_admin_dashboards_run_on_real_data(client, admin, teacher, make_user):
    student_id, student = make_user()
    publish(client, teacher[1])
    eid = exams.list_exams()[0]["exam_id"]
    client.post(f"/api/quizzes/{eid}/submit", json={"answers": [0]}, headers=student)

    overview = client.get("/api/admin/overview", headers=admin[1]).json()
    assert overview["submissions"] == 1 and overview["avg_percent"] == 100
    report = client.get(f"/api/admin/exams/{eid}/results", headers=admin[1]).json()
    assert report["submitted"][0]["id"] == student_id
    detail = client.get(f"/api/admin/students/{student_id}", headers=admin[1]).json()
    assert detail["topics"][0]["topic"] == "Nhà Lý"
    for path in ("/users", "/exams", "/students", "/analytics", "/insights"):
        assert client.get("/api/admin" + path, headers=admin[1]).status_code == 200, path


def test_admin_cannot_demote_or_lock_self(client, admin):
    uid = admin[0]
    assert client.patch(f"/api/admin/users/{uid}", json={"role": "student"}, headers=admin[1]).status_code == 400
    assert client.patch(f"/api/admin/users/{uid}", json={"is_active": False}, headers=admin[1]).status_code == 400
    assert client.delete(f"/api/admin/users/{uid}", headers=admin[1]).status_code == 400


def test_admin_creates_teacher_and_deleting_a_user_cleans_their_data(client, admin, make_user, kb, llm, fake_db):
    res = client.post("/api/admin/users", json={"name": "Cô Lan", "email": "lan@x.com", "password": "Matkhau123",
                                                "role": "teacher"}, headers=admin[1])
    assert res.json() == {"ok": True}
    assert fake_db["users"].find_one({"email": "lan@x.com"})["role"] == "teacher"

    student_id, student = make_user()
    client.post("/api/results", json={"title": "x", "score": 1, "total": 1,
                                      "items": [{"question": "Lê Lợi?", "correct": True}]}, headers=student)
    kb.docs = [(doc("Lê Lợi khởi nghĩa Lam Sơn chống quân Minh"), 0.4)]
    client.post("/api/chat", json={"message": "Lê Lợi khởi nghĩa Lam Sơn chống quân Minh?"}, headers=student)
    assert client.delete(f"/api/admin/users/{student_id}", headers=admin[1]).json() == {"ok": True}
    for name in (SCORES, ANSWERS, CHATS):
        assert fake_db[name].count_documents({"user_id": student_id}) == 0, name


def test_locking_or_changing_role_notifies_that_user(client, admin, make_user, monkeypatch):
    sent = []
    monkeypatch.setattr(hub, "publish", lambda event, **kw: sent.append((event["type"], kw)))
    student_id, _ = make_user()
    client.patch(f"/api/admin/users/{student_id}", json={"is_active": False}, headers=admin[1])
    client.patch(f"/api/admin/users/{student_id}", json={"name": "Tên mới"}, headers=admin[1])  # không cần báo
    assert sent == [("session_changed", {"user_ids": {student_id}})]
