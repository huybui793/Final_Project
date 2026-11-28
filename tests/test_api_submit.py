"""Test route nộp bài / tải tài liệu của api_server bằng FastAPI TestClient (DB, RAG được thay bằng bản giả)."""
import os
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
    pkg = types.ModuleType("database"); pkg.__path__ = []

    stubs = {
        "pymongo": pm, "pymongo.errors": pme, "database": pkg, "database.database": fake_db,
        "auth": types.SimpleNamespace(is_valid_email=lambda e: True, validate_password=lambda p: (True, [])),
        "core.pdf_process": types.SimpleNamespace(
            add_documents_to_retriever=None, create_retriever=None, create_vector_store=None,
            file_sha256=lambda p: "h", is_file_indexed=lambda *a: False, load_and_split_pdf=None, mark_file_indexed=None),
        "core.rag_pipeline": types.SimpleNamespace(answer_question=lambda *a: {}),
    }
    for name in ("core.teacher_exams", "core.admin_api", "core.admin_students", "core.realtime", "core.exam_manage"):
        m = types.ModuleType(name)
        m.build_router = lambda cu: __import__("fastapi").APIRouter()
        m.hub = types.SimpleNamespace(publish=lambda *a, **k: None)
        stubs[name] = m
    return stubs, results, quiz_rows, subs


ROLE = ["student"]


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
        sys.modules.pop("api_server", None)
        import api_server
        from fastapi.testclient import TestClient
        cls.api = api_server
        cls.client = TestClient(api_server.app)
        cls.headers = {"Authorization": "Bearer " + api_server._issue_token("u1")}

    @classmethod
    def tearDownClass(cls):
        cls.mods.stop(); cls.env.stop()
        sys.modules.pop("api_server", None)

    def setUp(self):
        self.results.clear(); self.quiz_rows.clear(); self.subs.clear()
        ROLE[0] = "student"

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

    def test_students_cannot_upload_to_shared_knowledge_base(self):
        r = self.client.post("/api/documents", files={"file": ("a.pdf", b"%PDF-1.4 x", "application/pdf")},
                             headers=self.headers)
        self.assertEqual(r.status_code, 403)

    def test_teachers_pass_the_role_check(self):
        ROLE[0] = "teacher"
        r = self.client.post("/api/documents", files={"file": ("a.txt", b"x", "text/plain")}, headers=self.headers)
        self.assertEqual(r.status_code, 415)  # qua kiểm tra quyền, dừng ở kiểm tra định dạng


if __name__ == "__main__":
    unittest.main()
