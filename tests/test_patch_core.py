"""Test cho: chấm bài ở server, teacher_exams, cổng chủ đề RAG.

Chạy từ thư mục gốc:  python -m unittest discover -s tests -t . -v
Các thư viện nặng (Mongo, Gemini...) được thay bằng bản giả nên test chạy offline.
"""
import sys
import types
import unittest
from unittest import mock

# ---------------------------------------------------------------- stub thư viện nặng
for name in ("dotenv", "langchain_google_genai", "core.ytb_process"):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["dotenv"].load_dotenv = getattr(sys.modules["dotenv"], "load_dotenv", lambda *a, **k: None)
sys.modules["langchain_google_genai"].ChatGoogleGenerativeAI = getattr(
    sys.modules["langchain_google_genai"], "ChatGoogleGenerativeAI", object
)
sys.modules["core.ytb_process"].search_youtube_videos = getattr(
    sys.modules["core.ytb_process"], "search_youtube_videos", lambda q: []
)

from core import exam_grading  # noqa: E402
from core import rag_pipeline as rp  # noqa: E402


# ================================================================ chấm bài
def _exam():
    return {
        "exam_id": "e1", "title": "Kiểm tra 15 phút", "deadline": None, "duration_minutes": 15,
        "questions": [
            {"question": "Ai đọc Tuyên ngôn Độc lập?",
             "options": ["A. Hồ Chí Minh", "B. Võ Nguyên Giáp", "C. Phạm Văn Đồng", "D. Trường Chinh"],
             "correct_answer": "A", "explanation": "Ngày 2-9-1945."},
            {"question": "Chiến thắng Điện Biên Phủ năm nào?",
             "options": ["1945", "1954", "1968", "1975"], "correct_answer": "B"},
            {"question": "Câu lỗi (đáp án ngoài phạm vi)", "options": ["x", "y"], "correct_answer": "D"},
        ],
    }


class GradingTests(unittest.TestCase):
    def test_payload_for_student_has_no_answer_or_explanation(self):
        quiz = exam_grading.exam_to_quiz(_exam())
        self.assertEqual(len(quiz["questions"]), 2)  # câu lỗi bị bỏ
        for q in quiz["questions"]:
            self.assertEqual(set(q), {"title", "options"})
        self.assertNotIn("Ngày 2-9-1945", str(quiz))
        self.assertEqual(quiz["questions"][0]["options"][0], "Hồ Chí Minh")  # bỏ tiền tố "A."

    def test_mode_defaults_to_practice_and_test_mode_is_passed_through(self):
        self.assertEqual(exam_grading.exam_to_quiz(_exam())["mode"], "practice")
        self.assertEqual(exam_grading.exam_to_quiz(_exam())["category"], "Luyện tập")
        quiz = exam_grading.exam_to_quiz({**_exam(), "mode": "test"})
        self.assertEqual((quiz["mode"], quiz["category"]), ("test", "Bài kiểm tra"))
        self.assertEqual(exam_grading.exam_to_quiz({**_exam(), "mode": "bậy"})["mode"], "practice")

    def test_grade_and_review(self):
        pairs = exam_grading.parse_exam(_exam())
        score, review = exam_grading.grade(pairs, [0, 2])
        self.assertEqual(score, 1)
        self.assertEqual([r["correct"] for r in review], [True, False])
        self.assertEqual(review[1]["correct_answer"], 1)
        self.assertEqual(review[0]["explanation"], "Ngày 2-9-1945.")

    def test_blank_answers_count_as_wrong(self):
        pairs = exam_grading.parse_exam(_exam())
        score, review = exam_grading.grade(pairs, [-1, -1])
        self.assertEqual(score, 0)
        self.assertFalse(any(r["correct"] for r in review))

    def test_answers_validation(self):
        pairs = exam_grading.parse_exam(_exam())
        self.assertTrue(exam_grading.answers_are_valid(pairs, [0, -1]))
        self.assertFalse(exam_grading.answers_are_valid(pairs, [0]))        # thiếu câu
        self.assertFalse(exam_grading.answers_are_valid(pairs, [0, 4]))     # ngoài phạm vi
        self.assertFalse(exam_grading.answers_are_valid(pairs, [-2, 0]))

    def test_exam_without_valid_question_gives_none(self):
        self.assertIsNone(exam_grading.exam_to_quiz({"exam_id": "x", "questions": [{"options": ["a"]}]}))


# ================================================================ teacher_exams
class TeacherExamsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import fastapi  # noqa: F401
            import pypdf  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("cần fastapi và pypdf")

        cls.published = []
        cls.inserted = []
        cls.stored = [{
            "exam_id": "e1", "title": "Bài 1", "questions": [{}, {}], "created_at": "2026-11-01",
            "deadline": "2026-12-01T00:00:00+00:00", "duration_minutes": 20,
        }]

        class Cursor(list):
            def sort(self, *a, **k):
                return self

        fake_db = types.ModuleType("database.database")
        fake_db.exams_col = types.SimpleNamespace(
            insert_one=lambda doc: cls.inserted.append(doc),
            find=lambda *a, **k: Cursor(cls.stored),
        )
        fake_db.now_iso = lambda: "now"
        fake_pkg = types.ModuleType("database")
        fake_pkg.__path__ = []
        fake_llm = types.ModuleType("core.exam_llm")
        fake_llm.call_llm = lambda prompt: ""
        fake_rt = types.ModuleType("core.realtime")
        fake_rt.hub = types.SimpleNamespace(publish=lambda *a, **k: cls.published.append((a, k)))
        cls._patch = mock.patch.dict(sys.modules, {
            "database": fake_pkg, "database.database": fake_db,
            "core.exam_llm": fake_llm, "core.realtime": fake_rt,
        })
        cls._patch.start()
        sys.modules.pop("core.teacher_exams", None)
        import core.teacher_exams as te
        cls.te = te
        cls.router = te.build_router(lambda: {"user_id": "t1", "role": "teacher"})
        cls.routes = {(m, r.path): r.endpoint for r in cls.router.routes for m in r.methods}

    @classmethod
    def tearDownClass(cls):
        cls._patch.stop()
        sys.modules.pop("core.teacher_exams", None)

    def setUp(self):
        self.published.clear()
        self.inserted.clear()

    def test_list_mine_no_longer_raises_nameerror(self):
        out = self.routes[("GET", "/api/teacher/exams")](user={"user_id": "t1", "role": "teacher"})
        self.assertEqual(out[0]["id"], "e1")
        self.assertEqual(out[0]["question_count"], 2)
        self.assertEqual(out[0]["deadline"], "2026-12-01T00:00:00+00:00")
        self.assertEqual(out[0]["duration_minutes"], 20)

    def test_publish_notifies_students_exactly_once(self):
        body = self.te.ExamBody(
            title=" Bài mới ", duration_minutes=15,
            questions=[{"title": "Q?", "options": ["a", "b", "c", "d"], "answer": 2, "explanation": "e"}],
        )
        self.routes[("POST", "/api/teacher/exams")](body=body, user={"user_id": "t1", "role": "teacher"})
        self.assertEqual(len(self.inserted), 1)
        self.assertEqual(self.inserted[0]["questions"][0]["correct_answer"], "C")
        self.assertEqual(len(self.published), 1)

    def test_deadline_parsing(self):
        from fastapi import HTTPException
        self.assertIsNone(self.te.parse_future_deadline(None))
        self.assertTrue(self.te.parse_future_deadline("2999-01-01T00:00:00Z").startswith("2999-01-01"))
        for bad in ("không phải ngày", "2000-01-01T00:00:00Z"):
            with self.assertRaises(HTTPException) as ctx:
                self.te.parse_future_deadline(bad)
            self.assertEqual(ctx.exception.status_code, 400)


# ================================================================ cổng chủ đề
class FakeStore:
    def __init__(self, distance, text):
        self.distance, self.text = distance, text

    def similarity_search_with_score(self, query, k=2):
        doc = types.SimpleNamespace(page_content=self.text, metadata={})
        return [(doc, self.distance)]


class GateTests(unittest.TestCase):
    def setUp(self):
        rp._topic_cache.clear()
        self.calls = []

        def fake_topic(query, raise_on_error=False):
            self.calls.append(query)
            return self.verdict

        self.verdict = False
        self._p = mock.patch.object(rp, "is_history_question", fake_topic)
        self._p.start()
        self._m = mock.patch.object(rp, "TOPIC_CHECK_MODE", "gray")
        self._m.start()

    def tearDown(self):
        self._p.stop()
        self._m.stop()

    def relevant(self, distance, text, query):
        return rp.check_relevance(FakeStore(distance, text), query, raise_on_error=True)

    def test_confident_in_domain_question_skips_llm(self):
        ok = self.relevant(0.40, "Hiệp định ký năm 1973 chấm dứt chiến tranh, lập lại hòa bình ở Việt Nam",
                           "Hiệp định nào chấm dứt chiến tranh, lập lại hòa bình?")
        self.assertTrue(ok)
        self.assertEqual(self.calls, [])

    def test_name_tokens_do_not_count_as_keyword_matches(self):
        # Ngay cả khi khoảng cách rất nhỏ, câu hỏi đời thường chứa tên riêng vẫn phải qua kiểm tra chủ đề.
        q = "Thành phố Hồ Chí Minh có quán cà phê nào đẹp?"
        self.assertFalse(self.relevant(0.30, "Chủ tịch Hồ Chí Minh đọc Tuyên ngôn Độc lập", q))
        self.assertEqual(self.calls, [q])

    def test_far_distance_blocked_without_llm(self):
        self.assertFalse(self.relevant(0.90, "Điện Biên Phủ", "Chiến thắng Điện Biên Phủ?"))
        self.assertEqual(self.calls, [])

    def test_alias_only_question_must_pass_topic_check(self):
        # Tài liệu có "Hồ Chí Minh" nhưng câu hỏi là đời thường: trước đây lọt vì alias_hits >= 1.
        doc = "Chủ tịch Hồ Chí Minh đọc Tuyên ngôn Độc lập"
        q = "Thành phố Hồ Chí Minh có quán cà phê nào đẹp?"
        self.verdict = False
        self.assertFalse(self.relevant(0.50, doc, q))
        self.assertEqual(self.calls, [q])

    def test_alias_only_history_question_allowed_when_topic_ok(self):
        self.verdict = True
        self.assertTrue(self.relevant(0.50, "Quang Trung đại phá quân Thanh", "Nguyễn Huệ là ai?"))
        self.assertEqual(len(self.calls), 1)

    def test_gray_zone_distance_asks_llm(self):
        text = "Cách mạng tháng Tám năm 1945 thành công"
        self.verdict = False
        self.assertFalse(self.relevant(0.70, text, "Cách mạng tháng Tám năm 1945 thế nào?"))
        self.assertEqual(len(self.calls), 1)

    def test_mode_off_restores_old_behaviour(self):
        with mock.patch.object(rp, "TOPIC_CHECK_MODE", "off"):
            self.assertTrue(self.relevant(0.50, "Quang Trung đại phá quân Thanh", "Nguyễn Huệ là ai?"))
        self.assertEqual(self.calls, [])

    def test_infrastructure_error_is_not_swallowed(self):
        def boom(query, raise_on_error=False):
            raise RuntimeError("429 RESOURCE_EXHAUSTED")

        with mock.patch.object(rp, "is_history_question", boom):
            with self.assertRaises(RuntimeError):
                self.relevant(0.50, "Quang Trung đại phá quân Thanh", "Nguyễn Huệ là ai?")


class OutOfDocumentsTests(unittest.TestCase):
    def test_off_topic_gets_refusal_not_youtube(self):
        with mock.patch.object(rp, "is_history_question", lambda q, raise_on_error=False: False), \
             mock.patch.object(rp, "youtube_fallback", side_effect=AssertionError("không được gọi YouTube")):
            r = rp.out_of_documents_response("Thành phố Hồ Chí Minh có quán cà phê nào đẹp?")
        self.assertEqual(r["type"], "rag_answer")
        self.assertIn("ngoài phạm vi lịch sử", r["answer"])

    def test_history_question_not_in_docs_still_gets_youtube(self):
        with mock.patch.object(rp, "is_history_question", lambda q, raise_on_error=False: True), \
             mock.patch.object(rp, "youtube_fallback", return_value={"type": "youtube_fallback"}):
            r = rp.out_of_documents_response("Chiến tranh Peloponnese diễn ra thế nào?")
        self.assertEqual(r["type"], "youtube_fallback")

    def test_llm_failure_returns_rag_error(self):
        def boom(q, raise_on_error=False):
            raise RuntimeError("429")

        with mock.patch.object(rp, "is_history_question", boom):
            r = rp.out_of_documents_response("abc")
        self.assertEqual(r["type"], "rag_error")


class DocumentTopicTests(unittest.TestCase):
    def _docs(self, n, text="Nội dung trang"):
        return [types.SimpleNamespace(page_content=f"{text} {i}", metadata={}) for i in range(n)]

    def test_sample_is_spread_and_bounded(self):
        out = rp.sample_document_text(self._docs(100))
        parts = out.split("\n---\n")
        self.assertEqual(len(parts), rp.DOC_SAMPLE_PAGES)
        self.assertIn("trang 0", parts[0])
        self.assertIn("trang 99", parts[-1])

    def test_blank_pages_ignored_and_empty_document_is_not_history(self):
        blank = [types.SimpleNamespace(page_content="  ", metadata={})]
        self.assertEqual(rp.sample_document_text(blank), "")
        self.assertFalse(rp.is_history_document(blank))

    def test_verdict_and_errors(self):
        docs = self._docs(3)
        with mock.patch.object(rp.llm_provider, "generate_json", lambda *a, **k: {"is_history": True}):
            self.assertTrue(rp.is_history_document(docs))
        with mock.patch.object(rp.llm_provider, "generate_json", lambda *a, **k: {"is_history": False}):
            self.assertFalse(rp.is_history_document(docs))
        with mock.patch.object(rp.llm_provider, "generate_json", lambda *a, **k: {"x": 1}):
            self.assertFalse(rp.is_history_document(docs))
            with self.assertRaises(ValueError):
                rp.is_history_document(docs, raise_on_error=True)

        def boom(*a, **k):
            raise RuntimeError("429")

        with mock.patch.object(rp.llm_provider, "generate_json", boom):
            self.assertFalse(rp.is_history_document(docs))
            with self.assertRaises(RuntimeError):
                rp.is_history_document(docs, raise_on_error=True)


class TopicClassifierTests(unittest.TestCase):
    def setUp(self):
        rp._topic_cache.clear()

    def _run(self, data, **kw):
        calls = []

        def fake_generate_json(prompt, model=None, fast=False):
            calls.append({"prompt": prompt, "fast": fast})
            return data

        with mock.patch.object(rp.llm_provider, "generate_json", fake_generate_json):
            result = rp.is_history_question("câu hỏi thử", **kw)
        self.last_calls = calls
        return result

    def test_valid_verdicts(self):
        self.assertTrue(self._run({"is_history": True}))
        rp._topic_cache.clear()
        self.assertFalse(self._run({"is_history": False}))

    def test_uses_the_fast_model(self):
        self._run({"is_history": True})
        self.assertTrue(self.last_calls[0]["fast"])

    def test_malformed_response_fails_closed(self):
        self.assertFalse(self._run({"is_history": "true"}))
        with self.assertRaises(ValueError):
            self._run({"oops": 1}, raise_on_error=True)


if __name__ == "__main__":
    unittest.main()
