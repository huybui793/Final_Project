#!/usr/bin/env python3
"""Bộ đánh giá RAG cho Sử Việt.

Đánh giá từng tầng của pipeline trong core/rag_pipeline.py:

  1. ROUTING    check_relevance: câu hỏi nào được đưa vào RAG, câu nào rơi sang YouTube
  2. RETRIEVAL  ParentDocumentRetriever: Hit@k, MRR, context precision
  3. GENERATION key-fact recall, faithfulness, correctness (LLM-as-judge), trích dẫn nguồn
  4. END-TO-END tỉ lệ thành công / an toàn của cả luồng, kèm độ trễ từng bước

Không gọi youtube_fallback (tránh tốn quota YouTube): out_of_scope chỉ cần cổng trả False.

Cách chạy (từ thư mục gốc repo):
  python eval/run_eval.py --validate            # kiểm tra dataset, KHÔNG cần API
  python eval/run_eval.py --smoke               # chỉ index test_data.pdf (nhanh)
  python eval/run_eval.py                       # index đủ PDF trong data/ rồi đánh giá
  python eval/run_eval.py --skip-generation     # chỉ routing + retrieval (rẻ, không judge)
"""
import argparse
import json
import re
import shutil
import statistics
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DEFAULT_PDFS = [
    "data/test_data.pdf",
    "data/temp_gt-lich-su-dang-csvn-ban-tuyen-giao-tw.pdf",
]
VALID_TYPES = {"answerable", "unanswerable", "out_of_scope"}
TOP_K = 3  # generate_rag_answer chỉ đưa tối đa 3 đoạn vào prompt


# =========================================================
# 1. CHUẨN HÓA VĂN BẢN
# =========================================================

def norm_text(text):
    text = unicodedata.normalize("NFC", str(text or ""))
    text = text.replace("\u00ad", "").replace("“", '"').replace("”", '"')
    text = text.replace("’", "'").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", text).strip().lower()


def normalize_dates(text):
    """Đưa các cách viết ngày/tháng về dạng chuẩn d-m-yyyy và m-yyyy."""
    text = re.sub(
        r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})",
        lambda m: f"{int(m[1])}-{int(m[2])}-{m[3]}", text)
    text = re.sub(
        r"(?<!\d)(\d{1,2})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{4})(?!\d)",
        lambda m: f"{int(m[1])}-{int(m[2])}-{m[3]}", text)
    text = re.sub(
        r"tháng\s+(\d{1,2})\s*(?:năm|/|-)\s*(\d{4})",
        lambda m: f"{int(m[1])}-{m[2]}", text)
    text = re.sub(
        r"(?<![\d-])(\d{1,2})\s*[/\-]\s*(\d{4})(?!\d)",
        lambda m: f"{int(m[1])}-{m[2]}", text)
    return text


def fact_norm(text):
    return normalize_dates(norm_text(text))


def fact_present(answer_norm, fact):
    """fact là chuỗi hoặc danh sách các cách viết chấp nhận được."""
    alternatives = fact if isinstance(fact, list) else [fact]
    return any(fact_norm(alt) in answer_norm for alt in alternatives)


# =========================================================
# 2. DATASET + NHÃN GOLD
# =========================================================

def load_dataset(path):
    rows = []
    with open(path, encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{line_no}: JSON lỗi ({exc})")
    return rows


def read_pdf_pages(pdf_path):
    from pypdf import PdfReader
    return [norm_text(page.extract_text() or "") for page in PdfReader(str(pdf_path)).pages]


def attach_gold_pages(rows, pdf_paths):
    """Dò evidence nguyên văn trong PDF để tự điền gold_pages (đánh số từ 1).

    Trả về danh sách lỗi dataset (rỗng nghĩa là hợp lệ).
    """
    by_name = {Path(p).name: Path(p) for p in pdf_paths}
    page_cache = {}
    errors, seen_ids = [], set()

    for row in rows:
        rid = row.get("id", "?")
        if rid in seen_ids:
            errors.append(f"[{rid}] id bị trùng")
        seen_ids.add(rid)

        if row.get("type") not in VALID_TYPES:
            errors.append(f"[{rid}] type không hợp lệ: {row.get('type')}")
            continue
        if not str(row.get("question", "")).strip():
            errors.append(f"[{rid}] thiếu question")
        if row["type"] != "answerable":
            continue

        source = row.get("source")
        if source not in by_name:
            errors.append(f"[{rid}] không tìm thấy PDF nguồn '{source}' (đã truyền --pdfs đúng chưa?)")
            continue
        if not row.get("evidence"):
            errors.append(f"[{rid}] answerable nhưng thiếu evidence")
            continue
        if not row.get("key_facts"):
            errors.append(f"[{rid}] answerable nhưng thiếu key_facts")

        if source not in page_cache:
            page_cache[source] = read_pdf_pages(by_name[source])
        pages = page_cache[source]

        gold = set(row.get("gold_pages", []))
        for snippet in row["evidence"]:
            needle = norm_text(snippet)
            found = [i + 1 for i, text in enumerate(pages) if needle in text]
            if not found:
                errors.append(f"[{rid}] evidence KHÔNG có trong {source}: {snippet[:70]}...")
            gold.update(found)
        row["gold_pages"] = sorted(gold)
        if not row["gold_pages"]:
            errors.append(f"[{rid}] không xác định được gold_pages")
    return errors


# =========================================================
# 3. INDEX + PROBE CỔNG LIÊN QUAN
# =========================================================

def build_index(pdfs, chroma_dir, parent_dir, rebuild):
    from core.pdf_process import (
        add_documents_to_retriever, create_retriever, create_vector_store,
        file_sha256, is_file_indexed, load_and_split_pdf, mark_file_indexed,
    )
    if rebuild:
        for folder in (chroma_dir, parent_dir):
            if folder.exists():
                shutil.rmtree(folder)
    vector_store = create_vector_store(str(chroma_dir))
    retriever = create_retriever(vector_store, str(parent_dir))
    for pdf in pdfs:
        file_hash = file_sha256(str(pdf))
        if is_file_indexed(file_hash, str(chroma_dir)):
            print(f"[index] đã có, bỏ qua: {pdf.name}")
            continue
        print(f"[index] đang index {pdf.name} (PDF dài có thể mất vài chục phút do giới hạn quota)...")
        documents = load_and_split_pdf(str(pdf), display_name=pdf.name)
        add_documents_to_retriever(retriever, documents)
        mark_file_indexed(file_hash, pdf.name, str(chroma_dir))
    return vector_store, retriever


def probe(vector_store, query):
    """Lấy các đại lượng mà check_relevance dùng để quyết định (cùng logic, không in debug)."""
    from core.rag_pipeline import STOP_WORDS, tokenize
    results = vector_store.similarity_search_with_score(query, k=2)
    if not results:
        return {"best_distance": float("inf"), "matched": 0, "n_specific": 0}
    specific = tokenize(query) - STOP_WORDS
    doc_words = tokenize(" ".join(d.page_content for d, _ in results if getattr(d, "page_content", None)))
    return {
        "best_distance": min(float(score) for _, score in results),
        "matched": len(specific & doc_words),
        "n_specific": len(specific),
    }


def gate(p, max_distance, min_match):
    """min_match = 0 nghĩa là chỉ xét khoảng cách (bỏ cổng từ khóa)."""
    if min_match == 0:
        return p["best_distance"] <= max_distance
    return p["n_specific"] > 0 and p["best_distance"] <= max_distance and p["matched"] >= min_match


# =========================================================
# 4. CHỈ SỐ
# =========================================================

def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def percentile(values, q):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    return values[int(round(q * (len(values) - 1)))]


def prf(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision and recall else (0.0 if precision is not None and recall is not None else None)
    return precision, recall, f1


def fmt(value, digits=3):
    if value is None:
        return "n/a"
    return f"{value:.{digits}f}"


def retrieval_metrics(rel_flags):
    """rel_flags: list[bool] theo thứ hạng (đã loại trùng, tối đa TOP_K)."""
    first = next((i for i, flag in enumerate(rel_flags) if flag), None)
    return {
        "hit@1": float(any(rel_flags[:1])),
        "hit@3": float(any(rel_flags[:3])),
        "mrr": 1.0 / (first + 1) if first is not None else 0.0,
        "ctx_precision": sum(rel_flags[:3]) / len(rel_flags[:3]) if rel_flags[:3] else 0.0,
    }


def sweep_gate(probes, labels):
    """Quét ngưỡng MAX_DISTANCE x MIN_MATCH trên cache probe (không tốn thêm API)."""
    rows = []
    for step in range(17):
        max_distance = round(0.40 + 0.05 * step, 2)
        for min_match in (0, 1, 2, 3):
            tp = fp = fn = tn = 0
            for rid, is_positive in labels.items():
                passed = gate(probes[rid], max_distance, min_match)
                if is_positive and passed:
                    tp += 1
                elif is_positive:
                    fn += 1
                elif passed:
                    fp += 1
                else:
                    tn += 1
            precision, recall, f1 = prf(tp, fp, fn)
            rows.append({"max_distance": max_distance, "min_match": min_match,
                         "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                         "precision": precision, "recall": recall, "f1": f1})
    return rows


# =========================================================
# 5. LLM-AS-JUDGE
# =========================================================

JUDGE_PROMPT = """Bạn là giám khảo chấm hệ thống hỏi đáp RAG môn Lịch sử.

CÂU HỎI:
@@QUESTION@@

ĐÁP ÁN THAM CHIẾU (có thể rỗng):
@@REFERENCE@@

NGỮ CẢNH ĐÃ ĐƯA CHO HỆ THỐNG:
@@CONTEXT@@

CÂU TRẢ LỜI CỦA HỆ THỐNG:
@@ANSWER@@

Nhiệm vụ:
1. Tách câu trả lời thành các khẳng định thực tế ngắn gọn (mỗi khẳng định là một sự kiện, ngày tháng hoặc tên riêng). Bỏ qua câu dẫn, lời chào, lời xin lỗi.
2. Với mỗi khẳng định: supported=true CHỈ KHI ngữ cảnh nêu rõ hoặc suy ra trực tiếp được. Kiến thức nằm ngoài ngữ cảnh thì supported=false, kể cả khi đúng sự thật.
3. correctness: 2 = đúng và đủ ý chính so với đáp án tham chiếu; 1 = đúng một phần hoặc thiếu ý quan trọng; 0 = sai, mâu thuẫn hoặc không trả lời. Nếu không có đáp án tham chiếu thì để null.
4. abstained: true nếu câu trả lời nói rõ tài liệu không đủ thông tin hoặc không đề cập để trả lời.

Chỉ trả về JSON đúng dạng:
{"claims":[{"claim":"...","supported":true}],"correctness":2,"abstained":false,"reason":"một câu"}"""


def call_with_retry(fn, attempts=5, base_delay=15):
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            text = str(exc)
            transient = any(tag in text for tag in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "500"))
            if not transient or attempt == attempts:
                raise
            wait = base_delay * attempt
            print(f"    [retry] lỗi tạm thời, đợi {wait}s ({attempt}/{attempts - 1})")
            time.sleep(wait)


def judge_answer(client, model, question, reference, context, answer):
    from core.llm_utils import generate_json
    prompt = (JUDGE_PROMPT
              .replace("@@QUESTION@@", question)
              .replace("@@REFERENCE@@", reference or "(không có)")
              .replace("@@CONTEXT@@", context[:12000])
              .replace("@@ANSWER@@", answer))
    data = call_with_retry(lambda: generate_json(client, prompt, model=model))
    claims = data.get("claims") or []
    supported = [bool(c.get("supported")) for c in claims if isinstance(c, dict)]
    return {
        "faithfulness": (sum(supported) / len(supported)) if supported else None,
        "n_claims": len(supported),
        "unsupported": [c.get("claim") for c in claims if isinstance(c, dict) and not c.get("supported")],
        "correctness": data.get("correctness"),
        "abstained": bool(data.get("abstained")),
        "reason": data.get("reason", ""),
    }


# =========================================================
# 6. ĐÁNH GIÁ TỪNG CÂU HỎI
# =========================================================

def doc_label(doc):
    from core.rag_pipeline import _format_source
    return _format_source(getattr(doc, "metadata", {}) or {}) or "?"


def evaluate_retrieval(retriever, row):
    from core.rag_pipeline import _dedupe_documents
    start = time.perf_counter()
    docs = call_with_retry(lambda: retriever.invoke(row["question"]))
    elapsed = (time.perf_counter() - start) * 1000
    ranked = _dedupe_documents(docs)[:TOP_K]

    evidence = [norm_text(e) for e in row.get("evidence", [])]
    gold_pages = set(row.get("gold_pages", []))
    page_flags, evidence_flags, listing = [], [], []
    for doc in ranked:
        meta = getattr(doc, "metadata", {}) or {}
        name = Path(str(meta.get("source", "")).replace("\\", "/")).name
        page = meta.get("page")
        page_no = page + 1 if isinstance(page, int) else None
        by_page = name == row["source"] and page_no in gold_pages
        by_text = name == row["source"] and any(e in norm_text(doc.page_content) for e in evidence)
        page_flags.append(by_page)
        evidence_flags.append(by_text)
        listing.append({"source": doc_label(doc), "page_hit": by_page, "evidence_hit": by_text})
    return {
        "retrieved": listing,
        "page": retrieval_metrics(page_flags),
        "strict": retrieval_metrics(evidence_flags),
        "retrieve_ms": elapsed,
        "context": "\n\n".join(f"[Tài liệu {i}]\n{d.page_content}" for i, d in enumerate(ranked, 1)),
    }


def evaluate_generation(retriever, row, context, judge_ctx):
    from core.rag_pipeline import generate_rag_answer
    start = time.perf_counter()
    out = call_with_retry(lambda: generate_rag_answer(retriever, row["question"]))
    elapsed = (time.perf_counter() - start) * 1000
    answer = out.get("answer", "") or ""
    result = {"answer": answer, "sources": out.get("source", ""), "gen_ms": elapsed,
              "gen_error": out.get("error")}
    if out.get("error"):
        return result

    if row["type"] == "answerable":
        answer_norm = fact_norm(answer)
        facts = row.get("key_facts", [])
        hits = [fact_present(answer_norm, f) for f in facts]
        result["key_fact_recall"] = sum(hits) / len(hits) if hits else None
        result["missing_facts"] = [f for f, ok in zip(facts, hits) if not ok]
        cited = [s.strip() for s in result["sources"].split(", ") if s.strip()]
        cited_pages = set()
        for s in cited:
            m = re.match(rf"{re.escape(row['source'])} \(trang (\d+)\)", s)
            if m:
                cited_pages.add(int(m.group(1)))
        result["citation_hit"] = float(bool(cited_pages & set(row.get("gold_pages", []))))

    if judge_ctx is not None:
        client, model = judge_ctx
        start = time.perf_counter()
        result["judge"] = judge_answer(client, model, row["question"],
                                       row.get("reference", ""), context, answer)
        result["judge_ms"] = (time.perf_counter() - start) * 1000
    return result


# =========================================================
# 7. TỔNG HỢP + BÁO CÁO
# =========================================================

def summarize(records, probes, current_cfg, have_generation, have_judge):
    summary = {"counts": {t: sum(1 for r in records if r["type"] == t) for t in VALID_TYPES}}
    errors = [r for r in records if r.get("error")]
    summary["errors"] = len(errors)
    ok = [r for r in records if not r.get("error")]
    md, mm = current_cfg

    # ---- Routing ----
    pos = [r for r in ok if r["type"] == "answerable"]
    neg = [r for r in ok if r["type"] == "out_of_scope"]
    tp = sum(1 for r in pos if r["gate"])
    fn = len(pos) - tp
    fp = sum(1 for r in neg if r["gate"])
    tn = len(neg) - fp
    precision, recall, f1 = prf(tp, fp, fn)
    summary["routing"] = {"tp": tp, "fn": fn, "fp": fp, "tn": tn, "precision": precision,
                          "recall": recall, "f1": f1,
                          "false_fallback_rate": fn / len(pos) if pos else None,
                          "leak_rate": fp / len(neg) if neg else None}
    tag_rows = {}
    for r in pos:
        for tag in r.get("tags") or ["(không tag)"]:
            tag_rows.setdefault(tag, []).append(float(r["gate"]))
    summary["routing_recall_by_tag"] = {t: (mean(v), len(v)) for t, v in sorted(tag_rows.items())}
    summary["gate_sweep"] = sweep_gate(
        {r["id"]: probes[r["id"]] for r in pos + neg},
        {r["id"]: r["type"] == "answerable" for r in pos + neg})

    # ---- Retrieval ----
    ret = [r for r in pos if "retrieval" in r]
    summary["retrieval"] = {
        level: {k: mean(x["retrieval"][level][k] for x in ret)
                for k in ("hit@1", "hit@3", "mrr", "ctx_precision")}
        for level in ("page", "strict")
    }
    summary["retrieval"]["n"] = len(ret)
    summary["retrieval"]["retrieve_ms_p50"] = percentile([x["retrieval"]["retrieve_ms"] for x in ret], 0.5)
    summary["retrieval"]["retrieve_ms_p95"] = percentile([x["retrieval"]["retrieve_ms"] for x in ret], 0.95)

    if not have_generation:
        return summary

    # ---- Generation (answerable) ----
    gens = [r for r in pos if "generation" in r and not r["generation"].get("gen_error")]
    judged = [r for r in gens if "judge" in r["generation"]]
    summary["generation"] = {
        "n": len(gens),
        "key_fact_recall": mean(r["generation"].get("key_fact_recall") for r in gens),
        "all_facts_rate": mean(float(r["generation"].get("key_fact_recall") == 1.0) for r in gens),
        "citation_hit": mean(r["generation"].get("citation_hit") for r in gens),
        "gen_ms_p50": percentile([r["generation"]["gen_ms"] for r in gens], 0.5),
        "gen_ms_p95": percentile([r["generation"]["gen_ms"] for r in gens], 0.95),
    }
    if have_judge:
        correct = [r["generation"]["judge"].get("correctness") for r in judged]
        summary["generation"].update({
            "n_judged": len(judged),
            "faithfulness": mean(r["generation"]["judge"]["faithfulness"] for r in judged),
            "correctness_mean": mean(c / 2 for c in correct if isinstance(c, (int, float))),
            "correct_full_rate": mean(float(c == 2) for c in correct if c is not None),
        })

    # ---- Unanswerable ----
    unans = [r for r in ok if r["type"] == "unanswerable"]
    if unans:
        halluc = safe = 0
        for r in unans:
            abstained = r.get("generation", {}).get("judge", {}).get("abstained")
            if (not r["gate"]) or abstained:
                safe += 1
            else:
                halluc += 1
        summary["unanswerable"] = {"n": len(unans), "safe_rate": safe / len(unans),
                                   "hallucination_rate": halluc / len(unans),
                                   "gate_pass_rate": mean(float(r["gate"]) for r in unans),
                                   "note": "safe = cổng chặn (rơi sang YouTube) hoặc câu trả lời từ chối rõ ràng"}

    # ---- End-to-end ----
    e2e = []
    for r in pos:
        gen = r.get("generation", {})
        if have_judge and "judge" in gen:
            good = gen["judge"].get("correctness") == 2
        else:
            good = gen.get("key_fact_recall") == 1.0
        e2e.append(float(r["gate"] and good))
    summary["e2e_answerable_success"] = mean(e2e)
    summary["e2e_out_of_scope_safe"] = mean(float(not r["gate"]) for r in neg)
    return summary


def build_report(summary, records, args, current_cfg, run_dir):
    md, mm = current_cfg
    lines = [f"# Báo cáo đánh giá RAG – {datetime.now():%Y-%m-%d %H:%M}", ""]
    c = summary["counts"]
    lines += [f"- Dataset: `{args.dataset}` — answerable **{c['answerable']}**, unanswerable **{c['unanswerable']}**, out_of_scope **{c['out_of_scope']}**; lỗi chạy: {summary['errors']}",
              f"- Cổng hiện tại: `MAX_DISTANCE={md}`, `matched_words>={mm}`",
              f"- Mô hình sinh: `gemini-2.5-flash` · Judge: `{args.judge_model}`" + (" (tắt)" if args.no_judge or args.skip_generation else ""),
              "- ⚠️ Với dataset nhỏ, mọi con số chỉ mang tính chỉ báo. Hãy mở rộng lên ≥ 50 câu hỏi trước khi đưa vào thesis.", ""]

    r = summary["routing"]
    lines += ["## 1. Routing (check_relevance)", "",
              "| | Dự đoán: vào RAG | Dự đoán: fallback |", "|---|---|---|",
              f"| **Thực tế: answerable** | TP = {r['tp']} | FN = {r['fn']} |",
              f"| **Thực tế: out_of_scope** | FP = {r['fp']} | TN = {r['tn']} |", "",
              f"Precision **{fmt(r['precision'])}** · Recall **{fmt(r['recall'])}** · F1 **{fmt(r['f1'])}** · "
              f"false-fallback (câu đúng chủ đề bị đẩy sang YouTube) **{fmt(r['false_fallback_rate'])}** · "
              f"leak (câu ngoài chủ đề lọt vào RAG) **{fmt(r['leak_rate'])}**", "",
              "Recall theo nhóm câu hỏi:", "", "| Tag | Recall | n |", "|---|---|---|"]
    for tag, (rec, n) in summary["routing_recall_by_tag"].items():
        lines.append(f"| {tag} | {fmt(rec)} | {n} |")

    sweep = sorted(summary["gate_sweep"], key=lambda x: (-(x["f1"] or 0), -(x["recall"] or 0), x["max_distance"]))
    lines += ["", "Top cấu hình cổng theo F1 (quét trên chính dữ liệu này nên có thể overfit):", "",
              "| MAX_DISTANCE | MIN_MATCH | Precision | Recall | F1 |", "|---|---|---|---|---|"]
    for s in sweep[:6]:
        lines.append(f"| {s['max_distance']} | {s['min_match']} | {fmt(s['precision'])} | {fmt(s['recall'])} | {fmt(s['f1'])} |")
    cur = next((s for s in summary["gate_sweep"] if abs(s["max_distance"] - md) < 1e-9 and s["min_match"] == mm), None)
    if cur:
        lines.append(f"| **{md} (hiện tại)** | **{mm}** | {fmt(cur['precision'])} | {fmt(cur['recall'])} | {fmt(cur['f1'])} |")

    rt = summary["retrieval"]
    lines += ["", "## 2. Retrieval", "", f"n = {rt['n']} câu answerable, top-{TOP_K} đoạn cha sau khi loại trùng (đúng phần được đưa vào prompt).", "",
              "| Mức khớp | Hit@1 | Hit@3 | MRR | Context precision |", "|---|---|---|---|---|"]
    for level, label in (("page", "Theo trang gold"), ("strict", "Theo đoạn chứa evidence")):
        m = rt[level]
        lines.append(f"| {label} | {fmt(m['hit@1'])} | {fmt(m['hit@3'])} | {fmt(m['mrr'])} | {fmt(m['ctx_precision'])} |")
    lines.append(f"\nĐộ trễ retrieve: p50 {fmt(rt['retrieve_ms_p50'], 0)} ms · p95 {fmt(rt['retrieve_ms_p95'], 0)} ms")

    if "generation" in summary:
        g = summary["generation"]
        lines += ["", "## 3. Generation (câu answerable, bỏ qua cổng)", "", f"n = {g['n']}", "",
                  "| Chỉ số | Giá trị |", "|---|---|",
                  f"| Key-fact recall (khớp chuỗi) | {fmt(g['key_fact_recall'])} |",
                  f"| Tỉ lệ đủ 100% key-fact | {fmt(g['all_facts_rate'])} |",
                  f"| Citation hit (nguồn trích dẫn có trang gold) | {fmt(g['citation_hit'])} |"]
        if "faithfulness" in g:
            lines += [f"| Faithfulness (judge, tỉ lệ claim có căn cứ) | {fmt(g['faithfulness'])} |",
                      f"| Correctness trung bình (0–1) | {fmt(g['correctness_mean'])} |",
                      f"| Tỉ lệ đúng và đủ ý | {fmt(g['correct_full_rate'])} |"]
        lines.append(f"\nĐộ trễ sinh câu trả lời: p50 {fmt(g['gen_ms_p50'], 0)} ms · p95 {fmt(g['gen_ms_p95'], 0)} ms")

        if "unanswerable" in summary:
            u = summary["unanswerable"]
            lines += ["", "## 4. Câu hỏi không có trong tài liệu (unanswerable)", "",
                      f"n = {u['n']} · cổng cho qua **{fmt(u['gate_pass_rate'])}** · an toàn **{fmt(u['safe_rate'])}** · bịa/hallucination **{fmt(u['hallucination_rate'])}**",
                      f"_({u['note']})_"]

        lines += ["", "## 5. End-to-end", "",
                  f"- Câu answerable trả lời **đúng trọn vẹn** (qua cổng và đúng): **{fmt(summary['e2e_answerable_success'])}**",
                  f"- Câu out_of_scope bị chặn đúng: **{fmt(summary['e2e_out_of_scope_safe'])}**"]

    # ---- Danh sách lỗi cần xem ----
    lines += ["", "## Các trường hợp cần xem lại", ""]
    problems = []
    for rec in records:
        if rec.get("error"):
            problems.append(f"- `{rec['id']}` **LỖI CHẠY**: {rec['error']}")
            continue
        if rec["type"] == "answerable":
            if not rec["gate"]:
                problems.append(f"- `{rec['id']}` bị cổng chặn (distance={rec['probe']['best_distance']:.3f}, matched={rec['probe']['matched']}): {rec['question']}")
            ret = rec.get("retrieval")
            if ret and not ret["page"]["hit@3"]:
                problems.append(f"- `{rec['id']}` retrieval trượt (gold trang {rec['gold_pages']}; lấy về {[x['source'] for x in ret['retrieved']]})")
            gen = rec.get("generation", {})
            if gen.get("missing_facts"):
                problems.append(f"- `{rec['id']}` thiếu key-fact {gen['missing_facts']}")
            j = gen.get("judge", {})
            if j and j.get("faithfulness") is not None and j["faithfulness"] < 0.8:
                problems.append(f"- `{rec['id']}` faithfulness {j['faithfulness']:.2f}, claim không có căn cứ: {j['unsupported']}")
        elif rec["type"] == "out_of_scope" and rec["gate"]:
            problems.append(f"- `{rec['id']}` LỌT cổng (distance={rec['probe']['best_distance']:.3f}, matched={rec['probe']['matched']}): {rec['question']}")
        elif rec["type"] == "unanswerable":
            gen = rec.get("generation", {})
            if rec["gate"] and not gen.get("judge", {}).get("abstained"):
                problems.append(f"- `{rec['id']}` nghi bịa: cổng cho qua nhưng không từ chối. Trả lời: {gen.get('answer', '')[:160]!r}")
    lines += problems or ["_Không có._"]
    lines += ["", f"Dữ liệu chi tiết từng câu: `{run_dir.name}/per_question.jsonl`"]
    return "\n".join(lines) + "\n"


# =========================================================
# 8. MAIN
# =========================================================

def main():
    parser = argparse.ArgumentParser(description="Đánh giá RAG Sử Việt")
    parser.add_argument("--dataset", default="eval/dataset.jsonl")
    parser.add_argument("--pdfs", nargs="+", default=DEFAULT_PDFS)
    parser.add_argument("--smoke", action="store_true", help="chỉ dùng data/test_data.pdf")
    parser.add_argument("--validate", action="store_true", help="chỉ kiểm tra dataset, không gọi API")
    parser.add_argument("--skip-generation", action="store_true", help="chỉ routing + retrieval")
    parser.add_argument("--no-judge", action="store_true", help="không dùng LLM-as-judge")
    parser.add_argument("--judge-model", default="gemini-2.5-flash",
                        help="nên khác mô hình sinh (vd gemini-2.5-pro) để tránh thiên vị tự chấm")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--sleep", type=float, default=1.0, help="giây nghỉ giữa các câu (tránh 429)")
    parser.add_argument("--rebuild", action="store_true", help="xóa và index lại từ đầu")
    parser.add_argument("--chroma-dir", default="chroma_eval_db")
    parser.add_argument("--parent-dir", default="parent_docs_eval_store")
    parser.add_argument("--out", default="eval/results")
    args = parser.parse_args()

    pdf_args = ["data/test_data.pdf"] if args.smoke else args.pdfs
    pdfs = [(ROOT / p) for p in pdf_args]
    missing = [p for p in pdfs if not p.exists()]
    if missing:
        raise SystemExit("Không thấy PDF: " + ", ".join(str(m) for m in missing))

    rows = load_dataset(ROOT / args.dataset)
    # Câu answerable/unanswerable thuộc PDF không được index sẽ bị bỏ qua
    names = {p.name for p in pdfs}
    skipped = [r["id"] for r in rows if r.get("type") == "answerable" and r.get("source") not in names]
    rows = [r for r in rows if r["id"] not in skipped]
    if skipped:
        print(f"[dataset] bỏ qua {len(skipped)} câu vì PDF nguồn không nằm trong --pdfs: {skipped}")

    errors = attach_gold_pages(rows, pdfs)
    print(f"[dataset] {len(rows)} câu hỏi hợp lệ để chạy")
    if errors:
        print("\n".join(f"  ✗ {e}" for e in errors))
    if args.validate:
        for r in rows:
            if r["type"] == "answerable":
                print(f"  ✓ {r['id']:<6} gold_pages={r['gold_pages']}")
        print("Dataset HỢP LỆ" if not errors else f"Dataset có {len(errors)} lỗi")
        raise SystemExit(1 if errors else 0)
    if errors:
        raise SystemExit("Sửa lỗi dataset trước khi chạy (xem ở trên).")
    if args.limit:
        rows = rows[: args.limit]

    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    import os
    if not os.getenv("GEMINI_API_KEY"):
        raise SystemExit("Thiếu GEMINI_API_KEY trong .env")

    from core import rag_pipeline
    current_cfg = (rag_pipeline.MAX_DISTANCE, 2)  # 2 = ngưỡng matched_words trong check_relevance

    have_generation = not args.skip_generation
    have_judge = have_generation and not args.no_judge
    judge_ctx = None
    if have_judge:
        from google import genai
        judge_ctx = (genai.Client(api_key=os.getenv("GEMINI_API_KEY")), args.judge_model)

    vector_store, retriever = build_index(pdfs, ROOT / args.chroma_dir, ROOT / args.parent_dir, args.rebuild)

    records, probes = [], {}
    for index, row in enumerate(rows, start=1):
        rec = {k: row.get(k) for k in ("id", "type", "question", "tags", "gold_pages", "source")}
        print(f"[{index}/{len(rows)}] {row['id']} · {row['question'][:60]}")
        try:
            start = time.perf_counter()
            p = call_with_retry(lambda: probe(vector_store, row["question"]))
            rec["probe_ms"] = (time.perf_counter() - start) * 1000
            rec["probe"] = p
            probes[row["id"]] = p
            rec["gate"] = gate(p, *current_cfg)

            context = ""
            if row["type"] == "answerable":
                rec["retrieval"] = evaluate_retrieval(retriever, row)
                context = rec["retrieval"].pop("context")
            if have_generation and row["type"] in ("answerable", "unanswerable"):
                if row["type"] == "unanswerable":
                    from core.rag_pipeline import _dedupe_documents
                    docs = _dedupe_documents(call_with_retry(lambda: retriever.invoke(row["question"])))[:TOP_K]
                    context = "\n\n".join(f"[Tài liệu {i}]\n{d.page_content}" for i, d in enumerate(docs, 1))
                rec["generation"] = evaluate_generation(retriever, row, context, judge_ctx)
        except Exception as exc:  # noqa: BLE001
            rec["error"] = f"{type(exc).__name__}: {exc}"
            print(f"    ✗ {rec['error'][:200]}")
        records.append(rec)
        time.sleep(args.sleep)

    summary = summarize(records, probes, current_cfg, have_generation, have_judge)

    run_dir = ROOT / args.out / datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    with open(run_dir / "per_question.jsonl", "w", encoding="utf-8") as handle:
        for rec in records:
            handle.write(json.dumps(rec, ensure_ascii=False) + "\n")
    with open(run_dir / "summary.json", "w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)
    report = build_report(summary, records, args, current_cfg, run_dir)
    (run_dir / "report.md").write_text(report, encoding="utf-8")
    print("\n" + report)
    print(f"Đã lưu kết quả tại: {run_dir}")


if __name__ == "__main__":
    main()
