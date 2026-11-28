"""Test cho eval/run_eval.py: định dạng nguồn mới, retry khi lỗi 429 bị nuốt, cổng tĩnh giống production."""
import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

for name in ("dotenv", "langchain_google_genai", "core.ytb_process"):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["dotenv"].load_dotenv = getattr(sys.modules["dotenv"], "load_dotenv", lambda *a, **k: None)
sys.modules["langchain_google_genai"].ChatGoogleGenerativeAI = getattr(
    sys.modules["langchain_google_genai"], "ChatGoogleGenerativeAI", object)
sys.modules["core.ytb_process"].search_youtube_videos = getattr(
    sys.modules["core.ytb_process"], "search_youtube_videos", lambda q: [])

from core import rag_pipeline as rp  # noqa: E402

_spec = importlib.util.spec_from_file_location("run_eval_under_test", Path(__file__).resolve().parents[1] / "eval" / "run_eval.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)


class CitationTests(unittest.TestCase):
    def test_new_source_format_is_parsed(self):
        src = "gt.pdf (trang 27, 30–32); other.pdf (trang 1)"
        self.assertEqual(ev.cited_pages(src, "gt.pdf"), {27, 30, 31, 32})
        self.assertEqual(ev.cited_pages(src, "other.pdf"), {1})
        self.assertEqual(ev.cited_pages(src, "missing.pdf"), set())

    def test_source_without_pages_or_empty(self):
        self.assertEqual(ev.cited_pages("gt.pdf", "gt.pdf"), set())
        self.assertEqual(ev.cited_pages("", "gt.pdf"), set())

    def test_matches_what_rag_pipeline_actually_produces(self):
        metas = [{"source": "D:/x/gt.pdf", "page": p} for p in (26, 29, 30)]
        produced = "; ".join(rp._format_sources(metas))
        self.assertEqual(ev.cited_pages(produced, "gt.pdf"), {27, 30, 31})


class RetryTests(unittest.TestCase):
    ROW = {"id": "x", "type": "answerable", "question": "q", "source": "gt.pdf", "gold_pages": [27], "key_facts": []}

    def run_with(self, outputs):
        calls = []

        def fake(retriever, query, search_query=None, note=""):
            calls.append((query, search_query, note))
            return outputs[min(len(calls) - 1, len(outputs) - 1)]

        with mock.patch.object(rp, "generate_rag_answer", fake), mock.patch.object(ev.time, "sleep", lambda s: None):
            res = ev.evaluate_generation(None, self.ROW, "ctx", None, search_query="q mở rộng", note="ghi chú")
        return res, calls

    def test_swallowed_429_is_retried_then_succeeds(self):
        res, calls = self.run_with([
            {"type": "rag_answer", "answer": "lỗi", "source": "", "error": "429 RESOURCE_EXHAUSTED"},
            {"type": "rag_answer", "answer": "ok", "source": "gt.pdf (trang 27)"},
        ])
        self.assertEqual(len(calls), 2)
        self.assertIsNone(res["gen_error"])
        self.assertEqual(res["citation_hit"], 1.0)

    def test_non_transient_error_is_not_retried(self):
        res, calls = self.run_with([{"type": "rag_answer", "answer": "x", "source": "", "error": "400 INVALID_ARGUMENT"}])
        self.assertEqual(len(calls), 1)
        self.assertIn("INVALID_ARGUMENT", res["gen_error"])

    def test_generation_gets_the_expanded_query_and_alias_note(self):
        _, calls = self.run_with([{"type": "rag_answer", "answer": "ok", "source": ""}])
        self.assertEqual(calls[0], ("q", "q mở rộng", "ghi chú"))


class GateMirrorTests(unittest.TestCase):
    def test_static_gate_accepts_alias_only_like_production(self):
        p = {"n_specific": 3, "best_distance": 0.5, "matched": 0, "alias_hits": 1}
        self.assertTrue(ev.gate(p, 0.75, 2))
        self.assertFalse(ev.gate({**p, "alias_hits": 0}, 0.75, 2))
        self.assertFalse(ev.gate(p, 0.45, 2))

    def test_probe_returns_signals_and_serializable_copy(self):
        class Store:
            def similarity_search_with_score(self, q, k=2):
                return [(types.SimpleNamespace(page_content="Quang Trung đại phá quân Thanh", metadata={}), 0.4)]

        signals, analysis = ev.probe(Store(), "Nguyễn Huệ là ai?")
        self.assertGreaterEqual(signals["alias_hits"], 1)
        self.assertIn("Nguyễn Huệ", [g.canonical for g in analysis.groups])
        json.dumps(ev.serializable(signals), ensure_ascii=False)  # không được ném lỗi


if __name__ == "__main__":
    unittest.main()
