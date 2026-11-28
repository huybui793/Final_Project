"""Test route nộp bài / tải tài liệu của api_server bằng FastAPI TestClient (DB, RAG được thay bằng bản giả)."""
import os
from datetime import datetime, timedelta, timezone
import sys
import types
import unittest
from unittest import mock


def _install_fakes():
    class Dup(Exception):
        pass

    pm = types.ModuleType("pymongo"); pme = types.ModuleType("pymongo.errors"); pme.DuplicateKeyError = Dup
    results, quiz_rows, subs = [], [], []

    class ResultsCol:
        def create_index(self, *a, **k): pass
        def insert_one(self, row):
            if row.get("exam_id") is not None and any(
                r["user_id"] == row["user_id"] and r["exam_id"] == row["exam_id"] for r in results
            ):
                raise Dup("E11000")  # giống unique index
            results.append(dict(row))
        def find(self, q, proj=None):
            return [r for r in results if all(r.get(k) == v for k, v in q.items() if not isinstance(v, dict))
                    and not ("$ne" in str(q) and r.get("exam_id") is None and "exam_id" in q)]

    fake_db = types.ModuleType("database.database")
    fake_db.db = {"learning_results": ResultsCol()}
    exam = {"exam_id": "e1", "title": "Bài 1", "deadline": None, "questions": [
        {"question": "Q1", "options": ["A. a", "B. b", "C. c", "D. d"], "correct_answer": "C", "explanation": "vì c"},
        {"question": "Q2", "options": ["x", "y"], "correct_answer": "A"}]}
    fake_db.get_all_exams = lambda: [exam]
    fake_db.get_exam_by_id = lambda i: exam if i == "e1" else None
    fake_db.get_user_by_id = lambda i: {"user_id": i, "role": ROLE[0], "name": "n", "email": "e", "is_active": True}
    fake_db.now_iso = lambda: "now"
    fake_db.register_user = lambda *a, **k: True
    fake_db.verify_login = lambda *a, **k: None
    fake_db.save_quiz_result = lambda *a: quiz_rows.append(a)
    fake_db.submit_exam = lambda *a: subs.append(a)
    attempts = fake_db.attempts = {}
    fake_db.start_exam_attempt = lambda e, u: attempts.setdefault((e, u), fake_db.attempt_clock())
    fake_db.get_exam_attempt = lambda e, u: attempts.get((e, u))
    fake_db.attempt_clock = lambda: datetime.now(timezone.utc).isoformat()
    fake_db.exam = exam
    pkg = types.ModuleType("database"); pkg.__path__ = []

    stubs = {
        "pymongo": pm, "pymongo.errors": pme, "database": pkg, "database.database": fake_db,
        "auth": types.SimpleNamespace(is_valid_email=lambda e: True, validate_password=lambda p: (True, [])),
        "core.pdf_process": types.SimpleNamespace(
            add_documents_to_retriever=None, create_retriever=lambda *a, **k: "retriever",
            create_vector_store=lambda *a, **k: "store",
            file_sha256=lambda p: "h",
            is_file_indexed=lambda fh, d="x", owner_id=None: (fh, owner_id) in DOCS["indexed"],
            list_private_documents=lambda owner, d="x": [e for e in DOCS["private"] if e["owner"] == owner],
            delete_private_documents=lambda store, ret, owner, d="x", file_hash=None: DOCS["deleted"].append((owner, file_hash)) or DOCS["delete_count"],
            load_and_split_pdf=None, mark_file_indexed=None,
            tag_documents=lambda docs, **k: docs),
        "core.rag_pipeline": types.SimpleNamespace(
            is_history_document=lambda docs, raise_on_error=False: DOCS["doc_check"](),
            answer_question=lambda retriever, store, q, owner_id=None: DOCS["chat_calls"].append(owner_id) or {"type": "rag_answer", "answer": "ok", "source": ""}),
    }
    for name in ("core.teacher_exams", "core.admin_api", "core.admin_students", "core.realtime", "core.exam_manage"):
        m = types.ModuleType(name)
        m.build_router = lambda cu, **kw: __import__("fastapi").APIRouter()
        m.hub = types.SimpleNamespace(publish=lambda *a, **k: None)
        stubs[name] = m
    return stubs, results, quiz_rows, subs


ROLE = ["student"]
DOCS = {"doc_check": lambda: True, "indexed": set(), "private": [], "deleted": [], "delete_count": 1, "chat_calls": []}


class SubmitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import fastapi.testclient  # noqa: F401
            import jwt  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("cần fastapi, httpx, PyJWT")
        cls.stubs, cls.results, cls.quiz_rows, cls.subs = _install_fakes()
        cls.env = mock.patch.dict(os.environ, {"SESSION_SECRET": "x" * 40, "MONGO_URI": "mongodb://x"})
        cls.mods = mock.patch.dict(sys.modules, cls.stubs)
        cls.env.start(); cls.mods.start()
        cls.addClassCleanup(cls.mods.stop)
        cls.addClassCleanup(cls.env.stop)
        sys.modules.pop("api_server", None)
        import api_server
        from fastapi.testclient import TestClient
        cls.api = api_server
        cls.client = TestClient(api_server.app)
        cls.headers = {"Authorization": "Bearer " + api_server._issue_token("u1")}

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop("api_server", None)

    def setUp(self):
        self.results.clear(); self.quiz_rows.clear(); self.subs.clear()
        ROLE[0] = "student"
        DOCS.update(doc_check=lambda: True, indexed=set(), private=[], deleted=[], delete_count=1, chat_calls=[])
        self.submitted = []
        self._ex = mock.patch.object(self.api, "_doc_executor", types.SimpleNamespace(submit=lambda *a: self.submitted.append(a)))
        self._ex.start()
        self.api._doc_jobs.clear()

    def tearDown(self):
        self._ex.stop()

    def test_quiz_list_never_contains_answers(self):
        r = self.client.get("/api/quizzes", headers=self.headers)
        self.assertEqual(r.status_code, 200)
        text = r.text
        self.assertNotIn('"answer"', text)
        self.assertNotIn("vì c", text)
        self.assertEqual(len(r.json()[0]["questions"]), 2)

    def test_submit_is_graded_on_server_and_returns_review(self):
        r = self.client.post("/api/quizzes/e1/submit", json={"answers": [2, 1]}, headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual((body["score"], body["total"]), (1, 2))
        self.assertEqual(body["review"][0]["correct_answer"], 2)
        self.assertEqual(body["review"][0]["explanation"], "vì c")
        self.assertEqual(len(self.subs), 1)

    def test_leaves_are_recorded_only_for_test_mode(self):
        r = self.client.post("/api/quizzes/e1/submit", json={"answers": [2, 1], "leaves": 2}, headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.subs[0][-1], 0)  # e1 là bài luyện tập: không ghi số lần rời tab

    def _as_test(self, minutes=10):
        self.stubs["database.database"].exam.update(mode="test", duration_minutes=minutes)
        self.addCleanup(lambda: self.stubs["database.database"].exam.pop("mode", None))
        self.stubs["database.database"].attempts.clear()
        self.addCleanup(self.stubs["database.database"].attempts.clear)

    def test_test_exam_cannot_be_submitted_without_starting(self):
        self._as_test()
        r = self.client.post("/api/quizzes/e1/submit", json={"answers": [2, 1]}, headers=self.headers)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.subs, [])

    def test_start_returns_server_remaining_time_and_is_idempotent(self):
        self._as_test(10)
        r1 = self.client.post("/api/quizzes/e1/start", headers=self.headers)
        self.assertEqual(r1.status_code, 200, r1.text)
        self.assertTrue(590 <= r1.json()["remaining_seconds"] <= 600)
        r2 = self.client.post("/api/quizzes/e1/start", headers=self.headers)  # tải lại trang không reset đồng hồ
        self.assertLessEqual(r2.json()["remaining_seconds"], r1.json()["remaining_seconds"])

    def test_submit_after_time_is_rejected_but_within_time_is_accepted(self):
        self._as_test(10)
        db = self.stubs["database.database"]
        db.attempts[("e1", "u1")] = (datetime.now(timezone.utc) - timedelta(minutes=11)).isoformat()
        r = self.client.post("/api/quizzes/e1/submit", json={"answers": [2, 1]}, headers=self.headers)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.subs, [])
        db.attempts[("e1", "u1")] = (datetime.now(timezone.utc) - timedelta(minutes=9)).isoformat()
        r = self.client.post("/api/quizzes/e1/submit", json={"answers": [2, 1], "leaves": 1}, headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.subs[0][-1], 1)

    def test_start_on_practice_exam_has_no_server_timer(self):
        r = self.client.post("/api/quizzes/e1/start", headers=self.headers)
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.json()["remaining_seconds"])

    def test_login_is_rate_limited_per_email(self):
        from core import rate_limit
        rate_limit.reset()
        with mock.patch.dict(os.environ, {"RATE_LIMIT_DISABLED": "0"}), \
                mock.patch.object(self.api, "verify_login", lambda *a, **k: (None, None, None)):
            codes = [self.client.post("/api/auth/login", json={"email": "a@b.vn", "password": "x" * 8}).status_code
                     for _ in range(9)]
            other = self.client.post("/api/auth/login", json={"email": "c@d.vn", "password": "x" * 8}).status_code
        rate_limit.reset()
        self.assertEqual(codes[:8], [401] * 8)
        self.assertEqual(codes[8], 429)
        self.assertEqual(other, 401)  # email khác không bị ảnh hưởng

    def test_negative_leaves_rejected(self):
        r = self.client.post("/api/quizzes/e1/submit", json={"answers": [2, 1], "leaves": -1}, headers=self.headers)
        self.assertEqual(r.status_code, 422)

    def test_second_submission_gets_409_and_writes_nothing_more(self):
        first = self.client.post("/api/quizzes/e1/submit", json={"answers": [2, 0]}, headers=self.headers)
        self.assertEqual(first.status_code, 200)
        # Mô phỏng race: bỏ qua bước kiểm tra "đã làm" để request thứ hai đi thẳng tới insert.
        with mock.patch.object(self.api, "_done_exam_ids", lambda uid: set()):
            second = self.client.post("/api/quizzes/e1/submit", json={"answers": [0, 0]}, headers=self.headers)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(len(self.results), 1)
        self.assertEqual(len(self.subs), 1)
        self.assertEqual(len(self.quiz_rows), 2)

    def test_invalid_answers_rejected_before_any_write(self):
        r = self.client.post("/api/quizzes/e1/submit", json={"answers": [9, 0]}, headers=self.headers)
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.results, [])

    def test_assignments_route_defined_once(self):
        paths = [r.path for r in self.api.app.routes if getattr(r, "path", "") == "/api/assignments"]
        self.assertEqual(len(paths), 1)

    PDF = {"file": ("a.pdf", b"%PDF-1.4 x", "application/pdf")}

    def test_student_upload_goes_to_a_private_store(self):
        r = self.client.post("/api/documents", files=self.PDF, headers=self.headers)
        self.assertEqual(r.status_code, 202, r.text)
        job_id, _tmp, file_hash, name, owner_id = self.submitted[0][1:6]
        self.assertEqual(owner_id, "u1")  # chủ sở hữu = chính học viên

    def test_teacher_upload_goes_to_the_shared_store(self):
        ROLE[0] = "teacher"
        r = self.client.post("/api/documents", files=self.PDF, headers=self.headers)
        self.assertEqual(r.status_code, 202, r.text)
        self.assertIsNone(self.submitted[0][5])

    def test_non_pdf_still_rejected(self):
        r = self.client.post("/api/documents", files={"file": ("a.txt", b"x", "text/plain")}, headers=self.headers)
        self.assertEqual(r.status_code, 415)

    def test_file_already_in_shared_store_is_a_duplicate_for_students(self):
        DOCS["indexed"].add(("h", None))
        r = self.client.post("/api/documents", files=self.PDF, headers=self.headers)
        self.assertEqual(r.json()["status"], "duplicate")
        self.assertEqual(self.submitted, [])

    def test_student_quota_is_enforced_but_not_for_teachers(self):
        DOCS["private"] = [{"owner": "u1", "id": str(i), "name": "x"} for i in range(self.api.MAX_PRIVATE_DOCS_PER_STUDENT)]
        r = self.client.post("/api/documents", files=self.PDF, headers=self.headers)
        self.assertEqual(r.status_code, 429)
        ROLE[0] = "teacher"
        r = self.client.post("/api/documents", files=self.PDF, headers=self.headers)
        self.assertEqual(r.status_code, 202)

    def test_list_only_returns_my_documents(self):
        DOCS["private"] = [{"owner": "u1", "id": "a", "name": "mine"}, {"owner": "u2", "id": "b", "name": "theirs"}]
        r = self.client.get("/api/documents", headers=self.headers)
        self.assertEqual([d["name"] for d in r.json()], ["mine"])

    def test_delete_is_scoped_to_the_caller(self):
        r = self.client.delete("/api/documents/abc", headers=self.headers)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(DOCS["deleted"], [("u1", "abc")])
        DOCS["delete_count"] = 0
        self.assertEqual(self.client.delete("/api/documents/zzz", headers=self.headers).status_code, 404)

    def test_chat_is_scoped_to_the_caller(self):
        r = self.client.post("/api/chat", json={"message": "Nguyễn Huệ là ai?"}, headers=self.headers)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(DOCS["chat_calls"], ["u1"])


    def _run_index(self):
        docs = [types.SimpleNamespace(page_content="Chiến thắng Điện Biên Phủ năm 1954", metadata={})]
        embedded = []
        patches = [
            mock.patch.object(self.api, "load_and_split_pdf", lambda *a, **k: docs),
            mock.patch.object(self.api, "_rag_resources", lambda: ("ret", "store")),
            mock.patch.object(self.api, "add_documents_to_retriever", lambda r, d: embedded.append(d)),
            mock.patch.object(self.api, "mark_file_indexed", lambda *a, **k: None),
            mock.patch.object(self.api, "_remove_file", lambda p: None),
        ]
        for p in patches:
            p.start()
        try:
            self.api._doc_jobs["j"] = {"id": "j", "user_id": "u1", "name": "a.pdf", "status": "queued",
                                       "pages": None, "eta_seconds": None, "error": None, "updated_at": 0}
            self.api._index_document("j", "tmp", "h", "a.pdf", "u1")
        finally:
            for p in patches:
                p.stop()
        return self.api._doc_jobs["j"], embedded

    def test_history_document_is_indexed(self):
        job, embedded = self._run_index()
        self.assertEqual(job["status"], "done")
        self.assertEqual(len(embedded), 1)

    def test_non_history_document_is_rejected_before_embedding(self):
        DOCS["doc_check"] = lambda: False
        job, embedded = self._run_index()
        self.assertEqual(job["status"], "error")
        self.assertIn("không thuộc chủ đề lịch sử", job["error"])
        self.assertEqual(embedded, [])

    def test_llm_failure_is_reported_as_temporary_not_wrong_topic(self):
        def boom():
            raise RuntimeError("429")

        DOCS["doc_check"] = boom
        job, embedded = self._run_index()
        self.assertEqual(job["status"], "error")
        self.assertIn("thử lại sau", job["error"])
        self.assertEqual(embedded, [])

    def test_topic_check_can_be_turned_off(self):
        DOCS["doc_check"] = lambda: False
        with mock.patch.dict(os.environ, {"DOC_TOPIC_CHECK": "off"}):
            job, embedded = self._run_index()
        self.assertEqual(job["status"], "done")

if __name__ == "__main__":
    unittest.main()
