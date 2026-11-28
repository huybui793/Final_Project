# Báo cáo đánh giá RAG – 2026-11-28 13:49

- Dataset: `eval/dataset.jsonl` — answerable **10**, unanswerable **2**, out_of_scope **6**; lỗi chạy: 0
- Cổng hiện tại: `MAX_DISTANCE=0.75`, `matched_words>=2`
- Mô hình sinh: `gemini-2.5-flash` · Judge: `gemini-2.5-flash` (tắt)
- ⚠️ Với dataset nhỏ, mọi con số chỉ mang tính chỉ báo. Hãy mở rộng lên ≥ 50 câu hỏi trước khi đưa vào thesis.

## 1. Routing (check_relevance)

| | Dự đoán: vào RAG | Dự đoán: fallback |
|---|---|---|
| **Thực tế: answerable** | TP = 10 | FN = 0 |
| **Thực tế: out_of_scope** | FP = 0 | TN = 6 |

Precision **1.000** · Recall **1.000** · F1 **1.000** · false-fallback (câu đúng chủ đề bị đẩy sang YouTube) **0.000** · leak (câu ngoài chủ đề lọt vào RAG) **0.000**

Recall theo nhóm câu hỏi:

| Tag | Recall | n |
|---|---|---|
| (không tag) | 1.000 | 2 |
| list | 1.000 | 2 |
| low_overlap | 1.000 | 2 |
| multi_fact | 1.000 | 5 |
| paraphrase | 1.000 | 2 |
| why | 1.000 | 1 |

Top cấu hình cổng theo F1 (quét trên chính dữ liệu này nên có thể overfit):

| MAX_DISTANCE | MIN_MATCH | Precision | Recall | F1 |
|---|---|---|---|---|
| 0.6 | 0 | 1.000 | 1.000 | 1.000 |
| 0.6 | 1 | 1.000 | 1.000 | 1.000 |
| 0.6 | 2 | 1.000 | 1.000 | 1.000 |
| 0.6 | 3 | 1.000 | 1.000 | 1.000 |
| 0.65 | 0 | 1.000 | 1.000 | 1.000 |
| 0.65 | 1 | 1.000 | 1.000 | 1.000 |
| **0.75 (hiện tại)** | **2** | 1.000 | 1.000 | 1.000 |

## 2. Retrieval

n = 10 câu answerable, top-3 đoạn cha sau khi loại trùng (đúng phần được đưa vào prompt).

| Mức khớp | Hit@1 | Hit@3 | MRR | Context precision |
|---|---|---|---|---|
| Theo trang gold | 0.800 | 1.000 | 0.900 | 0.600 |
| Theo đoạn chứa evidence | 0.800 | 1.000 | 0.900 | 0.467 |

Độ trễ retrieve: p50 424 ms · p95 934 ms

## Các trường hợp cần xem lại

_Không có._

Dữ liệu chi tiết từng câu: `20261128_134950/per_question.jsonl`
