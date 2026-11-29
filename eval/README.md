# Đánh giá RAG – Sử Việt

Đánh giá riêng từng tầng của pipeline để biết **lỗi nằm ở đâu**, thay vì chỉ nhìn câu trả lời cuối.

| Tầng | Câu hỏi cần trả lời | Chỉ số |
|---|---|---|
| Routing (`relevance.decide`) | Câu đúng chủ đề có vào RAG không? Câu ngoài chủ đề có bị chặn không? | Precision, Recall, F1, false-fallback, leak, recall theo tag, quét ngưỡng |
| Retrieval | Đoạn chứa đáp án có nằm trong 3 đoạn đưa vào prompt không? | Hit@1, Hit@3, MRR, context precision (theo trang và theo đoạn chứa evidence) |
| Generation | Câu trả lời có đủ ý, có căn cứ, có trích dẫn đúng trang không? | Key-fact recall, citation hit, faithfulness và correctness (LLM-as-judge) |
| Unanswerable | Khi tài liệu không có, hệ thống có bịa không? | Safe rate, hallucination rate |
| End-to-end | Cả luồng đúng bao nhiêu? | Tỉ lệ thành công, độ trễ p50/p95 |

## Chạy

```bash
python eval/run_eval.py --validate          # kiểm tra dataset, không cần API
python eval/run_eval.py --smoke             # chỉ index test_data.pdf (2 trang), chạy nhanh
python eval/run_eval.py --skip-generation   # routing + retrieval, không tốn lượt sinh/judge
python eval/run_eval.py                     # đầy đủ (index cả giáo trình 37 trang)
python eval/run_eval.py --judge-model <tên mô hình>   # judge khác mô hình sinh (phải còn khả dụng với tài khoản của bạn)
```

- Dùng DB riêng `chroma_eval_db/` và `parent_docs_eval_store/`, **không đụng** `chroma_db/` đang chạy thật. Lần đầu index giáo trình mất khoảng 10–30 phút (nạp theo lô 10 trang, tự chờ rồi thử lại khi chạm hạn mức embedding); các lần sau file đã có trong kho đánh giá được bỏ qua.
- Kết quả lưu ở `eval/results/<thời gian>/`: `report.md`, `summary.json`, `per_question.jsonl`.
- Không gọi `youtube_fallback` nên không tốn quota YouTube.

## Cấu trúc `dataset.jsonl`

Mỗi dòng một JSON:

| Trường | Ý nghĩa |
|---|---|
| `type` | `answerable` (tài liệu có đáp án), `unanswerable` (cùng chủ đề lịch sử nhưng tài liệu không có), `out_of_scope` (không liên quan) |
| `source` | Tên file PDF chứa đáp án (chỉ với `answerable`) |
| `evidence` | Đoạn trích **nguyên văn** từ PDF. Script tự dò ra `gold_pages`, không cần đánh số trang tay. Sai một chữ là `--validate` báo lỗi |
| `reference` | Đáp án tham chiếu cho judge |
| `key_facts` | Dữ kiện bắt buộc có trong câu trả lời. Phần tử có thể là danh sách các cách viết chấp nhận được. Ngày tháng được chuẩn hóa (`28/01/1941` = `28-1-1941` = `ngày 28 tháng 1 năm 1941`) |
| `tags` | Dùng để xem chỉ số theo nhóm, ví dụ `paraphrase`, `low_overlap`, `hard_negative`, `multi_fact` |

## Cách đọc kết quả

- **Recall routing thấp ở nhóm `paraphrase` / `low_overlap`**: cổng từ khóa đang quá cứng (cần ≥ 2 từ trùng). Thử `min_match` = 1 hoặc thay bằng cổng dựa trên LLM/hybrid.
- **Leak ở `hard_negative`**: cổng bị đánh lừa bởi từ trùng như "Hồ Chí Minh" trong câu hỏi thời tiết. Cần tăng ngưỡng khoảng cách.
- **Hit@3 thấp nhưng routing tốt**: lỗi ở retriever. Thử đổi kích thước chunk, thêm BM25/rerank, tăng `k`.
- **Hit@3 cao nhưng correctness thấp**: lỗi ở prompt hoặc mô hình sinh.
- **Faithfulness thấp**: mô hình dùng kiến thức ngoài ngữ cảnh. Siết lại quy tắc trong prompt.
- **Hallucination ở `unanswerable`**: cổng cho qua và mô hình không từ chối.

## Dùng cho thesis

1. **Mở rộng dataset lên ≥ 50–100 câu**, ưu tiên giáo trình Lịch sử Đảng (37 trang) (bộ mẫu hiện chỉ có 26 câu, phần lớn lấy từ `test_data.pdf` nên khá dễ). Thêm câu hỏi do giáo viên hoặc bạn học viết, vì câu do chính người làm hệ thống viết thường dễ hơn câu thật.
2. **So sánh cấu hình (ablation)**: chạy lại sau mỗi thay đổi và đặt các báo cáo cạnh nhau, ví dụ chunk 300/2000 và 500/2500, có/không BM25, có/không rerank, các ngưỡng cổng. Bảng quét ngưỡng trong báo cáo đã cho sẵn phần routing.
3. **Cảnh báo overfit**: bảng quét ngưỡng tối ưu trên chính dữ liệu đang đánh giá. Hãy chọn ngưỡng trên một tập dev và báo cáo kết quả trên tập test tách riêng.
4. **Thiên vị của judge**: judge mặc định cùng mô hình với bộ sinh (Gemini 2.5 Flash) nên có thể tự chấm cao. Dùng `--judge-model` khác (kiểm tra mô hình còn khả dụng, `gemini-2.5-pro` đã trả 404 với tài khoản mới) và tự chấm tay khoảng 20 câu để đối chiếu mức đồng thuận.
5. Chạy mỗi cấu hình 2–3 lần vì `temperature=0.2` làm câu trả lời không hoàn toàn lặp lại.

## Giới hạn đã biết

- `retriever.invoke` không trả điểm tương đồng, nên chỉ đo thứ hạng, không đo được khoảng cách từng đoạn.
- `key_facts` khớp theo chuỗi nên có thể bỏ sót cách diễn đạt khác (đã chuẩn hóa ngày tháng nhưng chưa xử lý đồng nghĩa). Cần xem thêm `correctness` của judge.
- Câu `unanswerable` thuộc chủ đề lịch sử nên rơi sang YouTube cũng được xem là an toàn; nếu muốn chặt hơn, bạn có thể tách riêng chỉ số "cổng cho qua".

## Cổng liên quan và bước kiểm tra chủ đề

`backend/rag/relevance.py` quyết định theo thứ tự: không có từ đặc trưng → khoảng cách > `MAX_DISTANCE` → ít hơn `MIN_MATCHED_WORDS` từ trùng → **kiểm tra chủ đề bằng LLM** (chỉ ở vùng khoảng cách `CONFIDENT_DISTANCE` < d ≤ `MAX_DISTANCE`).
Chọn chế độ bằng biến môi trường `RAG_TOPIC_CHECK`: `gray` (mặc định), `always` (chặt nhất, chậm hơn), `off` (hành vi cũ, để so sánh trước/sau).
Báo cáo có mục "Lý do quyết định của cổng" để thấy từng câu bị chặn hay cho qua ở bước nào.

## Khớp với code production (cập nhật)

Harness dùng đúng các hàm của `backend/rag/`, nên kết quả phản ánh hệ thống đang chạy:

- **Cổng liên quan**: `analyze_query` → `gate_signals` → `decide` (khoảng cách, từ khóa trùng *không tính từ trong tên riêng*, alias, kiểm tra chủ đề bằng LLM).
- **Truy xuất và sinh câu trả lời** dùng câu hỏi đã mở rộng alias và `alias_note`, giống `answer_question`.
- **Trích dẫn**: đọc định dạng nguồn `file (trang 1, 3–5); file2 (trang 2)` (`cited_pages`).
- **Lỗi 429 bị `generate_answer` nuốt**: harness thử lại khi lỗi trả về trong `error` là lỗi tạm thời (429/503/mạng). Câu vẫn lỗi sau 5 lần được loại khỏi chỉ số sinh câu trả lời (không tính là sai).
- `--sleep` mặc định 3 giây vì mỗi câu có thể tốn 3 lượt gọi (kiểm tra chủ đề, sinh, judge). Free tier vẫn hay chạm 429: tăng `--sleep 6` hoặc chạy `--skip-generation` / `--no-judge` trước.
- Đặt `RAG_TOPIC_CHECK=off` để so sánh cổng cũ với cổng mới trên cùng bộ dữ liệu; `always` để xem mức chặn tối đa.

Test của harness: `python -m pytest tests/test_eval_harness.py -q`.

- Khi LLM báo tài liệu không có câu trả lời (`KHONG_CO_TRONG_TAI_LIEU`), production chuyển sang gợi ý video; harness tính trường hợp này là **từ chối đúng** (an toàn).
