# Báo cáo đánh giá RAG – 2026-11-28 14:23

- Dataset: `eval/dataset.jsonl` — answerable **18**, unanswerable **2**, out_of_scope **6**; lỗi chạy: 5
- Cổng hiện tại: `MAX_DISTANCE=0.75`, `matched_words>=2`
- Mô hình sinh: `gemini-2.5-flash` · Judge: `gemini-2.5-pro`
- ⚠️ Với dataset nhỏ, mọi con số chỉ mang tính chỉ báo. Hãy mở rộng lên ≥ 50 câu hỏi trước khi đưa vào thesis.

## 1. Routing (check_relevance)

| | Dự đoán: vào RAG | Dự đoán: fallback |
|---|---|---|
| **Thực tế: answerable** | TP = 14 | FN = 0 |
| **Thực tế: out_of_scope** | FP = 1 | TN = 4 |

Precision **0.933** · Recall **1.000** · F1 **0.966** · false-fallback (câu đúng chủ đề bị đẩy sang YouTube) **0.000** · leak (câu ngoài chủ đề lọt vào RAG) **0.200**

Recall theo nhóm câu hỏi:

| Tag | Recall | n |
|---|---|---|
| (không tag) | 1.000 | 3 |
| list | 1.000 | 2 |
| low_overlap | 1.000 | 3 |
| multi_fact | 1.000 | 8 |
| paraphrase | 1.000 | 3 |

Top cấu hình cổng theo F1 (quét trên chính dữ liệu này nên có thể overfit):

| MAX_DISTANCE | MIN_MATCH | Precision | Recall | F1 |
|---|---|---|---|---|
| 0.6 | 0 | 1.000 | 1.000 | 1.000 |
| 0.6 | 1 | 1.000 | 1.000 | 1.000 |
| 0.6 | 2 | 1.000 | 1.000 | 1.000 |
| 0.6 | 3 | 1.000 | 1.000 | 1.000 |
| 0.65 | 0 | 1.000 | 1.000 | 1.000 |
| 0.65 | 1 | 1.000 | 1.000 | 1.000 |
| **0.75 (hiện tại)** | **2** | 0.933 | 1.000 | 0.966 |

## 2. Retrieval

n = 14 câu answerable, top-3 đoạn cha sau khi loại trùng (đúng phần được đưa vào prompt).

| Mức khớp | Hit@1 | Hit@3 | MRR | Context precision |
|---|---|---|---|---|
| Theo trang gold | 0.929 | 1.000 | 0.952 | 0.524 |
| Theo đoạn chứa evidence | 0.929 | 1.000 | 0.952 | 0.500 |

Độ trễ retrieve: p50 421 ms · p95 470 ms

## 3. Generation (câu answerable, bỏ qua cổng)

n = 0

| Chỉ số | Giá trị |
|---|---|
| Key-fact recall (khớp chuỗi) | n/a |
| Tỉ lệ đủ 100% key-fact | n/a |
| Citation hit (nguồn trích dẫn có trang gold) | n/a |
| Faithfulness (judge, tỉ lệ claim có căn cứ) | n/a |
| Correctness trung bình (0–1) | n/a |
| Tỉ lệ đúng và đủ ý | n/a |

Độ trễ sinh câu trả lời: p50 n/a ms · p95 n/a ms

## 4. Câu hỏi không có trong tài liệu (unanswerable)

n = 2 · cổng cho qua **0.500** · an toàn **0.500** · bịa/hallucination **0.500**
_(safe = cổng chặn (rơi sang YouTube) hoặc câu trả lời từ chối rõ ràng)_

## 5. End-to-end

- Câu answerable trả lời **đúng trọn vẹn** (qua cổng và đúng): **0.000**
- Câu out_of_scope bị chặn đúng: **0.800**

## Các trường hợp cần xem lại

- `td-01` **LỖI CHẠY**: ClientError: 404 NOT_FOUND. {'error': {'code': 404, 'message': 'This model models/gemini-2.5-pro is no longer available to new users. Please update your code to use models/gemini-3.1-pro-preview for the latest features and improvements. We recommend you to use the Interactions API (https://aistudio.google.com/docs/get-started).', 'status': 'NOT_FOUND'}}
- `td-02` **LỖI CHẠY**: ClientError: 404 NOT_FOUND. {'error': {'code': 404, 'message': 'This model models/gemini-2.5-pro is no longer available to new users. Please update your code to use models/gemini-3.1-pro-preview for the latest features and improvements. We recommend you to use the Interactions API (https://aistudio.google.com/docs/get-started).', 'status': 'NOT_FOUND'}}
- `td-04` **LỖI CHẠY**: ClientError: 404 NOT_FOUND. {'error': {'code': 404, 'message': 'This model models/gemini-2.5-pro is no longer available to new users. Please update your code to use models/gemini-3.1-pro-preview for the latest features and improvements. We recommend you to use the Interactions API (https://aistudio.google.com/docs/get-started).', 'status': 'NOT_FOUND'}}
- `td-07` **LỖI CHẠY**: ClientError: 404 NOT_FOUND. {'error': {'code': 404, 'message': 'This model models/gemini-2.5-pro is no longer available to new users. Please update your code to use models/gemini-3.1-pro-preview for the latest features and improvements. We recommend you to use the Interactions API (https://aistudio.google.com/docs/get-started).', 'status': 'NOT_FOUND'}}
- `un-02` nghi bịa: cổng cho qua nhưng không từ chối. Trả lời: 'Đã tìm thấy tài liệu liên quan nhưng chưa thể tạo câu trả lời. Vui lòng thử lại sau.'
- `oos-01` LỌT cổng (distance=0.746, matched=2): Cách nấu phở bò Hà Nội cho ngon?
- `oos-04` **LỖI CHẠY**: GoogleGenerativeAIError: Error embedding content: [Errno 11001] getaddrinfo failed

Dữ liệu chi tiết từng câu: `20261128_142313/per_question.jsonl`
