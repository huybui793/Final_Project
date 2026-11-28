"""Test quản lý bài kiểm tra: bài 'test' bắt buộc có giờ, danh sách trả về loại bài và số lần rời tab."""
import importlib
import sys
import types
import unittest
from unittest import mock


class _Col:
    def __init__(self, rows):
        self.rows = rows

    def find(self, q=None, proj=None):
        return _Cur(list(self.rows))

    def find_one(self, q=None, proj=None):
        return self.rows[0] if self.rows else None

    def update_one(self, flt, upd):
        self.rows[0].update(upd["$set"])


class _Cur(list):
    def sort(self, *a):
        return self


def _load(exam, subs):
    fake_db = types.ModuleType("database.database")
    fake_db.db = {"learning_results": _Col([])}
    fake_db.exams_col = _Col([exam])
    fake_db.exam_submissions_col = _Col(subs)
    fake_db.write_admin_log = lambda *a, **k: None
    pkg = types.ModuleType("database"); pkg.__path__ = []
    admin = types.ModuleType("core.admin_api"); admin.users_col = _Col([])
    rt = types.ModuleType("core.realtime"); rt.hub = types.SimpleNamespace(publish=lambda *a, **k: None)
    stubs = {"database": pkg, "database.database": fake_db, "core.admin_api": admin, "core.realtime": rt}
    return stubs


class ExamManageTests(unittest.TestCase):
    def setUp(self):
        try:
            import fastapi.testclient  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("cần fastapi")
        self.exam = {"_id": 1, "exam_id": "e1", "title": "T", "created_by": "t1", "mode": "test",
                     "duration_minutes": 20, "deadline": None,
                     "questions": [{"question": "Q", "options": ["a", "b"], "correct_answer": "A"}]}
        subs = [{"exam_id": "e1", "student_id": "s1", "leaves": 2}, {"exam_id": "e1", "student_id": "s2", "leaves": 0}]
        p = mock.patch.dict(sys.modules, _load(self.exam, subs)); p.start(); self.addCleanup(p.stop)
        sys.modules.pop("core.exam_manage", None)
        self.mod = importlib.import_module("core.exam_manage")
        self.addCleanup(lambda: sys.modules.pop("core.exam_manage", None))
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        app = FastAPI()
        app.include_router(self.mod.build_router(lambda: {"user_id": "t1", "role": "teacher"}))
        self.client = TestClient(app)

    def _body(self, minutes):
        return {"title": "T", "duration_minutes": minutes, "deadline": None,
                "questions": [{"title": "Q", "options": ["a", "b"], "answer": 0}]}

    def test_removing_duration_from_test_exam_is_rejected(self):
        r = self.client.put("/api/manage/exams/e1", json=self._body(None))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.exam["duration_minutes"], 20)

    def test_changing_duration_of_test_exam_is_allowed(self):
        r = self.client.put("/api/manage/exams/e1", json=self._body(30))
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.exam["duration_minutes"], 30)

    def test_practice_exam_may_have_no_duration(self):
        self.exam["mode"] = "practice"
        r = self.client.put("/api/manage/exams/e1", json=self._body(None))
        self.assertEqual(r.status_code, 200, r.text)

    def test_list_reports_mode_and_leaves(self):
        item = self.client.get("/api/manage/exams").json()[0]
        self.assertEqual(item["mode"], "test")
        self.assertEqual((item["leaves_total"], item["leaves_students"]), (2, 1))


if __name__ == "__main__":
    unittest.main()
