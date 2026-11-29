"""Test API trợ lý AI (nhớ ngữ cảnh) và tải tài liệu (kho chung / kho riêng)."""
import pytest

from backend.config import settings
from backend.db import documents
from backend.db.mongo import CHATS, MESSAGES
from backend.rag import store
from backend.services.document_jobs import jobs
from tests.conftest import doc

PDF = b"%PDF-1.4 fake"
TRAN = doc("Trần Hưng Đạo chỉ huy quân dân Đại Việt kháng chiến chống quân Nguyên Mông.")


# ============================================================ chat
def test_chat_starts_a_conversation_and_remembers_it(client, make_user, kb, llm, fake_db):
    kb.docs = [(TRAN, 0.4)]
    _, headers = make_user()
    first = client.post("/api/chat", json={"message": "Trần Hưng Đạo kháng chiến chống quân Nguyên?"},
                        headers=headers).json()
    assert first["kind"] == "rag" and first["chat_id"]
    assert fake_db[MESSAGES].count_documents({"chat_id": first["chat_id"]}) == 2

    llm.text_reply = lambda p: "Trần Hưng Đạo mất năm nào?" if "CÂU HỎI MỚI" in p else "Năm 1300."
    second = client.post("/api/chat", json={"message": "Ông ấy mất năm nào?", "chat_id": first["chat_id"]},
                         headers=headers).json()
    assert second["chat_id"] == first["chat_id"]
    assert kb.search_calls[-1][0].startswith("Trần Hưng Đạo mất năm nào?")

    listed = client.get("/api/chats", headers=headers).json()
    assert len(listed) == 1 and listed[0]["title"].startswith("Trần Hưng Đạo")
    detail = client.get(f"/api/chats/{first['chat_id']}", headers=headers).json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"] * 2


def test_chat_search_is_scoped_to_the_caller(client, make_user, kb, llm):
    user_id, headers = make_user()
    client.post("/api/chat", json={"message": "Nhà Trần"}, headers=headers)
    assert kb.search_calls[0][1] == user_id


def test_other_users_chat_is_not_accessible(client, make_user, kb, llm):
    kb.docs = [(TRAN, 0.4)]
    _, alice = make_user()
    _, bob = make_user()
    chat_id = client.post("/api/chat", json={"message": "Trần Hưng Đạo kháng chiến chống quân Nguyên?"},
                          headers=alice).json()["chat_id"]
    assert client.get(f"/api/chats/{chat_id}", headers=bob).status_code == 404
    assert client.post("/api/chat", json={"message": "x", "chat_id": chat_id}, headers=bob).status_code == 404
    assert client.delete(f"/api/chats/{chat_id}", headers=bob).status_code == 404
    assert client.delete(f"/api/chats/{chat_id}", headers=alice).json() == {"ok": True}


def test_temporary_errors_are_not_saved_to_history(client, make_user, kb, llm, fake_db):
    kb.fail = RuntimeError("429")
    _, headers = make_user()
    res = client.post("/api/chat", json={"message": "Trần Hưng Đạo là ai?"}, headers=headers).json()
    assert res["kind"] == "error" and res["chat_id"] is None
    assert fake_db[CHATS].count_documents({}) == 0


def test_chat_returns_time_hint(client, make_user, kb, llm, monkeypatch):
    from backend.rag import youtube

    monkeypatch.setattr(youtube, "search_videos", lambda q: [])
    _, headers = make_user()
    res = client.post("/api/chat", json={"message": "Năm 1288 có sự kiện gì?"}, headers=headers).json()
    assert res["time_hint"] == {"years": [1288]}


# ============================================================ tài liệu
@pytest.fixture
def indexing(kb, monkeypatch, llm):
    """Nạp tài liệu chạy ngay trong test; PDF giả có 2 trang lịch sử."""
    monkeypatch.setattr(store, "load_pdf_pages", lambda path, display_name=None: [
        doc("Khởi nghĩa Lam Sơn do Lê Lợi lãnh đạo.", source=display_name), doc("Trang 2", source=display_name)])
    return kb


def upload(client, headers, content=PDF, name="bai.pdf"):
    res = client.post("/api/documents", files={"file": (name, content, "application/pdf")}, headers=headers)
    jobs.wait_all()
    return res


def test_student_upload_goes_to_a_private_store(client, make_user, indexing):
    user_id, headers = make_user()
    job = upload(client, headers).json()
    assert client.get(f"/api/documents/{job['id']}", headers=headers).json()["status"] == "done"
    assert {d.metadata["owner_id"] for d in indexing.added} == {user_id}
    assert {d.metadata["scope"] for d in indexing.added} == {"private"}
    assert [d["name"] for d in client.get("/api/documents", headers=headers).json()] == ["bai.pdf"]


def test_teacher_upload_goes_to_the_shared_store(client, make_user, indexing):
    _, headers = make_user("teacher")
    upload(client, headers)
    assert all("owner_id" not in d.metadata for d in indexing.added)
    assert documents.is_indexed(next(iter({d.metadata["file_hash"] for d in indexing.added})), None)


def test_non_pdf_is_rejected(client, make_user, indexing):
    _, headers = make_user()
    assert upload(client, headers, name="a.docx").status_code == 415
    assert upload(client, headers, content=b"not a pdf").status_code == 422


def test_file_already_in_shared_store_is_a_duplicate(client, make_user, indexing):
    _, teacher = make_user("teacher")
    _, student = make_user()
    upload(client, teacher)
    assert upload(client, student).json()["status"] == "duplicate"


def test_student_quota_is_enforced(client, make_user, indexing, monkeypatch):
    monkeypatch.setattr(settings, "max_private_docs_per_student", 1)
    _, headers = make_user()
    upload(client, headers)
    assert upload(client, headers, content=PDF + b"2").status_code == 429


def test_delete_is_scoped_to_the_caller(client, make_user, indexing):
    alice_id, alice = make_user()
    _, bob = make_user()
    upload(client, alice)
    file_id = client.get("/api/documents", headers=alice).json()[0]["id"]
    assert client.delete(f"/api/documents/{file_id}", headers=bob).status_code == 404
    assert client.delete(f"/api/documents/{file_id}", headers=alice).json() == {"ok": True}
    assert indexing.deleted == [(alice_id, file_id)]
    assert client.get("/api/documents", headers=alice).json() == []


def test_non_history_document_is_rejected_before_embedding(client, make_user, indexing, llm):
    llm.json_reply = {"is_history": False}
    _, headers = make_user()
    job = upload(client, headers).json()
    status = client.get(f"/api/documents/{job['id']}", headers=headers).json()
    assert status["status"] == "error" and "không thuộc chủ đề lịch sử" in status["error"]
    assert indexing.added == []


def test_llm_failure_is_reported_as_temporary(client, make_user, indexing, llm):
    llm.fail = RuntimeError("quota")
    _, headers = make_user()
    job = upload(client, headers).json()
    assert "thử lại" in client.get(f"/api/documents/{job['id']}", headers=headers).json()["error"]


def test_topic_check_can_be_turned_off(client, make_user, indexing, llm, monkeypatch):
    monkeypatch.setattr(settings, "doc_topic_check", False)
    llm.json_reply = {"is_history": False}
    _, headers = make_user()
    job = upload(client, headers).json()
    assert client.get(f"/api/documents/{job['id']}", headers=headers).json()["status"] == "done"


def test_legacy_manifest_is_imported_once(tmp_path):
    path = tmp_path / "indexed_files.json"
    path.write_text('{"h1": {"name": "chung.pdf", "file_hash": "h1"},'
                    ' "u1:h2": {"name": "rieng.pdf", "file_hash": "h2", "owner_id": "u1"}}', encoding="utf-8")
    assert documents.import_legacy_manifest(path) == 2
    assert documents.import_legacy_manifest(path) == 0
    assert documents.is_indexed("h1") and documents.list_private("u1")[0]["name"] == "rieng.pdf"


def test_teacher_manages_the_shared_store(client, make_user, indexing):
    teacher_id, teacher = make_user("teacher", name="Cô Lan")
    _, student = make_user()
    upload(client, teacher)
    rows = client.get("/api/manage/documents", headers=teacher).json()
    assert [(r["name"], r["pages"], r["uploaded_by"]) for r in rows] == [("bai.pdf", 2, "Cô Lan")]

    assert client.get("/api/manage/documents", headers=student).status_code == 403
    assert client.delete("/api/manage/documents/khong-co", headers=teacher).status_code == 404
    assert client.delete(f"/api/manage/documents/{rows[0]['id']}", headers=teacher).json() == {"ok": True}
    assert indexing.deleted == [(None, rows[0]["id"])]
    assert client.get("/api/manage/documents", headers=teacher).json() == []
    # Học sinh tải PDF riêng: không hiện trong kho chung.
    upload(client, student, content=PDF + b"rieng")
    assert client.get("/api/manage/documents", headers=teacher).json() == []


def test_failed_indexing_removes_partial_chunks(client, make_user, indexing):
    _, headers = make_user()

    def fail(documents, **_):
        indexing.added.extend(documents)
        raise RuntimeError("429 hết hạn mức giữa chừng")

    indexing.add_documents = fail
    job = upload(client, headers).json()
    assert client.get(f"/api/documents/{job['id']}", headers=headers).json()["status"] == "error"
    assert len(indexing.deleted) == 1  # phần nạp dở đã được dọn
