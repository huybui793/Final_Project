"""Test công cụ đánh giá eval/run_eval.py: đọc nguồn trích dẫn, thử lại khi lỗi 429, cổng tĩnh giống production."""
import importlib.util
import json
import types
from pathlib import Path


from backend.rag.answer import format_sources

_spec = importlib.util.spec_from_file_location("run_eval", Path(__file__).resolve().parents[1] / "eval" / "run_eval.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)

ROW = {"id": "x", "type": "answerable", "question": "q", "source": "gt.pdf", "gold_pages": [27], "key_facts": []}


def test_cited_pages_match_what_production_produces():
    produced = "; ".join(format_sources([{"source": "D:/x/gt.pdf", "page": p} for p in (26, 29, 30)]))
    assert ev.cited_pages(produced, "gt.pdf") == {27, 30, 31}
    assert ev.cited_pages("gt.pdf (trang 27, 30–32); b.pdf (trang 1)", "b.pdf") == {1}
    assert ev.cited_pages("", "gt.pdf") == set()


def run_with(monkeypatch, outputs):
    calls = []

    def fake(retriever, question, search_query=None, note=""):
        calls.append((question, search_query, note))
        return outputs[min(len(calls) - 1, len(outputs) - 1)]

    monkeypatch.setattr(ev, "generate_rag_answer", fake)
    monkeypatch.setattr(ev.time, "sleep", lambda s: None)
    return ev.evaluate_generation(None, ROW, "ctx", None, search_query="q mở rộng", note="ghi chú"), calls


def test_swallowed_429_is_retried_then_succeeds(monkeypatch):
    res, calls = run_with(monkeypatch, [{"answer": "lỗi", "source": "", "error": "429 RESOURCE_EXHAUSTED"},
                                        {"answer": "ok", "source": "gt.pdf (trang 27)", "error": None}])
    assert len(calls) == 2 and res["gen_error"] is None and res["citation_hit"] == 1.0
    assert calls[0] == ("q", "q mở rộng", "ghi chú")


def test_non_transient_error_is_not_retried(monkeypatch):
    res, calls = run_with(monkeypatch, [{"answer": "x", "source": "", "error": "400 INVALID_ARGUMENT"}])
    assert len(calls) == 1 and "INVALID_ARGUMENT" in res["gen_error"]


def test_generate_rag_answer_uses_production_generation(llm):
    retriever = types.SimpleNamespace(invoke=lambda q: [types.SimpleNamespace(
        page_content="Nội dung", metadata={"source": "gt.pdf", "page": 26})])
    out = ev.generate_rag_answer(retriever, "q", search_query="q2")
    assert out == {"answer": "Câu trả lời.", "source": "gt.pdf (trang 27)", "error": None}


def test_static_gate_and_probe_mirror_production():
    p = {"n_specific": 3, "best_distance": 0.5, "matched": 0, "alias_hits": 1}
    assert ev.gate(p, 0.75, 2) and not ev.gate({**p, "alias_hits": 0}, 0.75, 2)

    class Store:
        def similarity_search_with_score(self, q, k=4):
            return [(types.SimpleNamespace(page_content="Quang Trung đại phá quân Thanh", metadata={}), 0.4)]

    signals, analysis = ev.probe(Store(), "Nguyễn Huệ là ai?")
    assert signals["alias_hits"] >= 1 and "Nguyễn Huệ" in [g.canonical for g in analysis.groups]
    json.dumps(ev.serializable(signals), ensure_ascii=False)


def test_not_in_documents_counts_as_abstain(llm):
    llm.text_reply = "KHONG_CO_TRONG_TAI_LIEU"
    retriever = types.SimpleNamespace(invoke=lambda q: [types.SimpleNamespace(page_content="x", metadata={})])
    assert ev.looks_like_abstain(ev.generate_rag_answer(retriever, "q")["answer"])
