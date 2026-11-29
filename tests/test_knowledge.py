"""Test vòng bổ sung tri thức: ghi nhận câu hỏi chưa có tài liệu, học từ video, 3 mức tin cậy, duyệt."""
import pytest

from backend.db import gaps, video_notes
from backend.rag import llm as real_llm
from backend.rag import youtube
from backend.rag.answer import answer_question, format_sources
from backend.services import video_notes as service
from backend.services.realtime import hub
from tests.conftest import FakeKB, doc

VIDEO = {"video_id": "v938", "title": "Ngô Quyền và trận Bạch Đằng 938", "url": "https://www.youtube.com/watch?v=v938",
         "channel_id": "UC_SU", "channel_title": "Kênh Sử", "duration_seconds": 600}
QUESTION = "Vì sao chiến thắng Bạch Đằng năm 938 có ý nghĩa đặc biệt?"
NOTES = {"is_history": True, "topic": "Bắc thuộc", "summary": "Ngô Quyền đánh tan quân Nam Hán.",
         "points": [{"time": "01:10", "text": "Năm 938 Ngô Quyền đánh tan quân Nam Hán trên sông Bạch Đằng."},
                    {"time": "04:30", "text": "Chiến thắng Bạch Đằng chấm dứt hơn một nghìn năm Bắc thuộc."}]}


@pytest.fixture
def env(client, make_user, kb, llm, monkeypatch):
    """Một học sinh vừa hỏi câu tài liệu không có -> trợ lý gợi ý VIDEO."""
    monkeypatch.setattr(youtube, "search_videos", lambda q: [dict(VIDEO)])
    gemini_calls = []

    def fake_video(url, prompt):
        gemini_calls.append(url)
        return env.notes

    monkeypatch.setattr(real_llm, "generate_json_from_youtube", fake_video)
    sent = []
    monkeypatch.setattr(hub, "publish", lambda event, **kw: sent.append((event["type"], kw)))

    class Env:
        notes = NOTES

    env = Env()
    env.client, env.kb, env.llm, env.gemini_calls, env.sent = client, kb, llm, gemini_calls, sent
    env.student_id, env.student = make_user()
    env.teacher_id, env.teacher = make_user("teacher")

    def ask(headers=None, message=QUESTION):
        return client.post("/api/chat", json={"message": message}, headers=headers or env.student).json()

    def learn(headers=None, video_id="v938"):
        res = client.post(f"/api/videos/{video_id}/learn", headers=headers or env.student)
        service.jobs.wait_all()
        return res

    def status(headers=None, video_id="v938"):
        return client.get(f"/api/videos/{video_id}", headers=headers or env.student).json()

    env.ask, env.learn, env.status = ask, learn, status
    return env


# ============================================================ tầng 1: câu hỏi chưa có tài liệu
def test_unanswered_question_is_recorded_and_grouped_for_teachers(env):
    reply = env.ask()
    assert reply["kind"] == "videos" and reply["videos"][0]["video_id"] == "v938"
    assert reply["videos"][0]["note_status"] is None
    env.ask()

    summary = env.client.get("/api/manage/gaps", headers=env.teacher).json()
    topic = summary["topics"][0]
    assert summary["total"] == 2
    assert topic["topic"] == "Bắc thuộc" and topic["count"] == 2 and topic["students"] == 1
    assert topic["questions"][0] == {"question": QUESTION, "count": 2, "last_asked": topic["last_asked"]}

    assert env.client.get("/api/manage/gaps", headers=env.student).status_code == 403
    res = env.client.post("/api/manage/gaps/resolve", json={"topic": "Bắc thuộc"}, headers=env.teacher).json()
    assert res == {"resolved": 2}
    assert env.client.get("/api/manage/gaps", headers=env.teacher).json()["total"] == 0


def test_answered_and_off_topic_questions_are_not_recorded(env, fake_db):
    env.kb.docs = [(doc("Đảng Cộng sản Việt Nam ra đời năm 1930 tại Hương Cảng."), 0.3)]
    env.ask(message="Đảng Cộng sản Việt Nam ra đời năm 1930 ở đâu?")
    env.llm.json_reply = {"is_history": False}
    env.ask(message="Cách nấu phở bò?")
    assert fake_db[gaps.GAPS].count_documents({}) == 0


# ============================================================ tầng 2: học từ video
def test_only_videos_suggested_to_you_can_be_learned(env):
    assert env.learn(video_id="bat-ky").status_code == 404
    assert env.gemini_calls == []


def test_long_videos_are_refused(env, monkeypatch):
    monkeypatch.setattr(youtube, "search_videos", lambda q: [{**VIDEO, "duration_seconds": 3600}])
    env.ask()
    res = env.learn()
    assert res.status_code == 400 and "30 phút" in res.json()["detail"]


def test_learning_gives_the_student_immediate_but_labelled_access(env, make_user):
    env.ask()
    first = env.learn().json()
    assert first["status"] in ("processing", "pending")
    assert env.client.get("/api/videos/v938", headers=env.student).json()["status"] == "pending"
    assert {d.metadata["scope"] for d in env.kb.added} == {"video_pending"}
    assert ("video_ready", {"user_ids": {env.student_id}}) in env.sent

    # Hỏi lại: lần này trả lời được, NHƯNG ghi rõ là chưa kiểm duyệt.
    env.llm.text_reply = "Chiến thắng Bạch Đằng chấm dứt hơn một nghìn năm Bắc thuộc."
    reply = env.ask()
    assert reply["kind"] == "rag" and reply["unverified"] is True
    assert reply["sources"] == ["Video: Ngô Quyền và trận Bạch Đằng 938 (phút 01:10) – chưa được giáo viên kiểm duyệt"]
    assert "CHƯA KIỂM DUYỆT" in env.llm.prompts[-1]

    # Học sinh khác chưa yêu cầu video này thì KHÔNG dùng ghi chú chưa duyệt.
    _, other = make_user()
    assert env.ask(headers=other)["kind"] == "videos"


def test_gemini_reads_each_video_only_once(env, make_user):
    env.ask()
    env.learn()
    other_id, other = make_user()
    env.ask(headers=other)
    assert env.learn(headers=other).json()["request_count"] == 2
    assert len(env.gemini_calls) == 1
    assert "v938" in video_notes.pending_ids_for(other_id)


def test_non_history_video_fails_and_is_not_retried(env):
    env.notes = {"is_history": False, "points": []}
    env.ask()
    env.learn()
    assert env.status()["status"] == "failed"
    assert env.learn().json()["error"] == service.NOT_HISTORY  # không gọi Gemini lần nữa
    assert len(env.gemini_calls) == 1 and env.kb.added == []


def test_temporary_failure_can_be_retried(env, monkeypatch):
    env.ask()
    monkeypatch.setattr(real_llm, "generate_json_from_youtube", lambda url, prompt: (_ for _ in ()).throw(
        RuntimeError("429")))
    env.learn()
    assert env.status()["status"] == "failed"
    monkeypatch.setattr(real_llm, "generate_json_from_youtube", lambda url, prompt: NOTES)
    env.learn()
    assert env.status()["status"] == "pending"


def test_trusted_channel_goes_straight_to_the_shared_store(env, make_user):
    assert env.client.post("/api/manage/channels", json={"channel_id": "UC_SU", "title": "Kênh Sử"},
                           headers=env.teacher).json() == {"ok": True}
    env.ask()
    env.learn()
    assert env.status()["status"] == "approved"
    assert {d.metadata["scope"] for d in env.kb.added} == {"video"}
    assert env.client.get("/api/manage/gaps", headers=env.teacher).json()["total"] == 0  # đã có nguồn

    _, other = make_user()
    env.llm.text_reply = "Chiến thắng Bạch Đằng chấm dứt hơn một nghìn năm Bắc thuộc."
    reply = env.ask(headers=other)
    assert reply["kind"] == "rag" and reply["unverified"] is False


# ============================================================ giáo viên duyệt
def test_review_queue_and_approval_promote_without_reembedding(env, make_user):
    env.ask()
    env.learn()
    queue = env.client.get("/api/manage/videos", headers=env.teacher).json()
    assert [q["video_id"] for q in queue] == ["v938"]
    detail = env.client.get("/api/manage/videos/v938", headers=env.teacher).json()
    assert detail["points_text"].startswith("[01:10] Năm 938")

    added_before = len(env.kb.added)
    res = env.client.post("/api/manage/videos/v938/approve", json={}, headers=env.teacher).json()
    assert res["status"] == "approved"
    assert len(env.kb.added) == added_before  # chỉ đổi nhãn, không nạp lại
    assert {d.metadata["scope"] for d, _ in env.kb.docs} == {"video"}
    assert ("video_approved", {"user_ids": {env.student_id}}) in env.sent

    _, other = make_user()
    env.llm.text_reply = "Chiến thắng Bạch Đằng chấm dứt hơn một nghìn năm Bắc thuộc."
    assert env.ask(headers=other)["unverified"] is False
    assert env.client.post("/api/manage/videos/v938/approve", json={}, headers=env.teacher).status_code == 409


def test_teacher_can_correct_notes_before_approving(env):
    env.ask()
    env.learn()
    edited = "[01:10] Năm 938, Ngô Quyền đánh tan quân Nam Hán.\n[05:00] Năm 939 Ngô Quyền xưng vương."
    env.client.post("/api/manage/videos/v938/approve", json={"points_text": edited}, headers=env.teacher)
    note = video_notes.get("v938")
    assert [p["time"] for p in note["points"]] == ["01:10", "05:00"]
    texts = " ".join(d.page_content for d, _ in env.kb.docs)
    assert "xưng vương" in texts and "hơn một nghìn năm" not in texts


def test_rejection_removes_notes_and_tells_the_student_why(env):
    env.ask()
    env.learn()
    assert env.client.post("/api/manage/videos/v938/reject", json={"reason": " "},
                           headers=env.teacher).status_code == 400
    res = env.client.post("/api/manage/videos/v938/reject", json={"reason": "Video ghi sai năm."},
                          headers=env.teacher).json()
    assert res["status"] == "rejected" and env.kb.docs == []
    assert ("video_rejected", {"user_ids": {env.student_id}}) in env.sent
    mine = env.client.get("/api/videos", headers=env.student).json()
    assert mine[0]["review_note"] == "Video ghi sai năm."
    assert env.learn().json()["status"] == "rejected"  # không tạo lại ghi chú đã bị từ chối
    assert len(env.gemini_calls) == 1


def test_students_cannot_review(env):
    env.ask()
    env.learn()
    assert env.client.post("/api/manage/videos/v938/approve", json={}, headers=env.student).status_code == 403
    assert env.client.get("/api/manage/channels", headers=env.student).status_code == 403


# ============================================================ RAG ưu tiên nguồn đã duyệt
VERIFIED = doc("Năm 938 Ngô Quyền đánh tan quân Nam Hán trên sông Bạch Đằng, mở ra thời kỳ độc lập.", source="sgk.pdf")
PENDING = doc("[01:10] Năm 938 Ngô Quyền đánh tan quân Nam Hán trên sông Bạch Đằng.", source="Video: X",
              source_type="video", video_id="v1", scope="video_pending", start="01:10")


def test_verified_sources_are_preferred_over_unverified_notes(llm):
    kb = FakeKB([(VERIFIED, 0.35), (PENDING, 0.3)])
    result = answer_question(kb, "Năm 938 Ngô Quyền đánh quân Nam Hán thế nào?", owner_id="u1", video_ids=["v1"])
    assert result.kind == "rag" and result.unverified is False
    assert result.sources == ["sgk.pdf (trang 1)"]
    assert "CHƯA KIỂM DUYỆT" not in llm.prompts[-1]


def test_unverified_notes_are_used_when_verified_sources_lack_the_answer(llm):
    llm.text_reply = lambda p: "KHONG_CO_TRONG_TAI_LIEU" if "CHƯA KIỂM DUYỆT" not in p else "Theo video chưa kiểm duyệt…"
    kb = FakeKB([(VERIFIED, 0.35), (PENDING, 0.3)])
    result = answer_question(kb, "Năm 938 Ngô Quyền đánh quân Nam Hán thế nào?", owner_id="u1", video_ids=["v1"])
    assert result.kind == "rag" and result.unverified is True


def test_video_sources_and_note_text_roundtrip():
    metas = [PENDING.metadata, {**PENDING.metadata, "start": "04:30"}, {"source": "a.pdf", "page": 0}]
    assert format_sources(metas) == ["Video: X (phút 01:10, 04:30) – chưa được giáo viên kiểm duyệt", "a.pdf (trang 1)"]
    points = service.text_to_points("[01:10] Ý một\n• Ý hai không có giờ\n\n[1:02:03] Ý ba")
    assert points == [{"time": "01:10", "text": "Ý một"}, {"time": "", "text": "Ý hai không có giờ"},
                      {"time": "1:02:03", "text": "Ý ba"}]
    assert service.text_to_points(service.points_to_text(points)) == points
    assert youtube.parse_duration("PT1H2M3S") == 3723 and youtube.parse_duration("bad") is None


def test_deleting_a_student_removes_their_gaps_and_requests(env, make_user, fake_db):
    env.ask()
    env.learn()
    _, admin = make_user("admin")
    env.client.delete(f"/api/admin/users/{env.student_id}", headers=admin)
    assert fake_db[gaps.GAPS].count_documents({}) == 0
    assert video_notes.get("v938")["requested_by"] == []


def test_teacher_can_regenerate_poor_notes(env):
    env.ask()
    env.learn()
    env.notes = {**NOTES, "points": [{"time": "06:30", "text": "Chiến thắng mở ra thời kỳ độc lập lâu dài."}]}
    res = env.client.post("/api/manage/videos/v938/regenerate", headers=env.teacher)
    assert res.json()["status"] == "processing"
    service.jobs.wait_all()
    note = video_notes.get("v938")
    assert note["status"] == "pending" and [p["time"] for p in note["points"]] == ["06:30"]
    assert len(env.gemini_calls) == 2
    assert [d.page_content.count("[") for d, _ in env.kb.docs] == [1]  # ghi chú cũ đã bị xóa
    assert note["requested_by"] == [env.student_id]


def test_prompt_asks_to_cover_the_whole_video(env):
    prompts = []
    env.ask()
    import backend.rag.llm as llm_module
    original = llm_module.generate_json_from_youtube
    llm_module.generate_json_from_youtube = lambda url, prompt: prompts.append(prompt) or NOTES
    try:
        env.learn()
    finally:
        llm_module.generate_json_from_youtube = original
    assert "TOÀN BỘ video" in prompts[0] and "KẾT QUẢ" in prompts[0]
