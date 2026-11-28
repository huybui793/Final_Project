# Báo cáo đánh giá RAG – 2026-11-28 14:01

- Dataset: `eval/dataset.jsonl` — answerable **18**, unanswerable **2**, out_of_scope **6**; lỗi chạy: 0
- Cổng hiện tại: `MAX_DISTANCE=0.75`, `matched_words>=2`
- Mô hình sinh: `gemini-2.5-flash` · Judge: `gemini-2.5-flash` (tắt)
- ⚠️ Với dataset nhỏ, mọi con số chỉ mang tính chỉ báo. Hãy mở rộng lên ≥ 50 câu hỏi trước khi đưa vào thesis.

## 1. Routing (check_relevance)

| | Dự đoán: vào RAG | Dự đoán: fallback |
|---|---|---|
| **Thực tế: answerable** | TP = 18 | FN = 0 |
| **Thực tế: out_of_scope** | FP = 1 | TN = 5 |

Precision **0.947** · Recall **1.000** · F1 **0.973** · false-fallback (câu đúng chủ đề bị đẩy sang YouTube) **0.000** · leak (câu ngoài chủ đề lọt vào RAG) **0.167**

Recall theo nhóm câu hỏi:

| Tag | Recall | n |
|---|---|---|
| (không tag) | 1.000 | 4 |
| list | 1.000 | 2 |
| low_overlap | 1.000 | 3 |
| multi_fact | 1.000 | 10 |
| paraphrase | 1.000 | 3 |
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
| **0.75 (hiện tại)** | **2** | 0.947 | 1.000 | 0.973 |

## 2. Retrieval

n = 18 câu answerable, top-3 đoạn cha sau khi loại trùng (đúng phần được đưa vào prompt).

| Mức khớp | Hit@1 | Hit@3 | MRR | Context precision |
|---|---|---|---|---|
| Theo trang gold | 0.722 | 0.889 | 0.796 | 0.389 |
| Theo đoạn chứa evidence | 0.722 | 0.889 | 0.796 | 0.370 |

Độ trễ retrieve: p50 425 ms · p95 488 ms

## Các trường hợp cần xem lại

- `td-01` retrieval trượt (gold trang [1]; lấy về ['temp_gt-lich-su-dang-csvn-ban-tuyen-giao-tw.pdf (trang 35)', 'temp_gt-lich-su-dang-csvn-ban-tuyen-giao-tw.pdf (trang 12)', 'temp_gt-lich-su-dang-csvn-ban-tuyen-giao-tw.pdf (trang 35)'])
- `gt-05` retrieval trượt (gold trang [14]; lấy về ['temp_gt-lich-su-dang-csvn-ban-tuyen-giao-tw.pdf (trang 13)', 'temp_gt-lich-su-dang-csvn-ban-tuyen-giao-tw.pdf (trang 37)', 'temp_gt-lich-su-dang-csvn-ban-tuyen-giao-tw.pdf (trang 32)'])
- `un-02` nghi bịa: cổng cho qua nhưng không từ chối. Trả lời: ''
- `oos-01` LỌT cổng (distance=0.746, matched=2): Cách nấu phở bò Hà Nội cho ngon?

Dữ liệu chi tiết từng câu: `20261128_140153/per_question.jsonl`
