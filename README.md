# Sử Việt — trợ lý học lịch sử Việt Nam

Ứng dụng học lịch sử Việt Nam: dòng thời gian, thư viện (nhân vật, địa danh, câu chuyện, bộ sưu tập),
trợ lý AI trả lời dựa trên tài liệu (RAG), luyện tập và bài kiểm tra do giáo viên giao.

## Kiến trúc

```
frontend/   Next.js 16 (App Router, React 19, Tailwind v4). Chỉ máy chủ Next gọi API Python.
api_server.py   FastAPI: đăng nhập (JWT), chat RAG, tài liệu PDF, bài tập/kiểm tra, chấm điểm.
core/       RAG (rag_pipeline, pdf_process), đề thi (teacher_exams, exam_manage, exam_grading),
            quản trị (admin_*), giới hạn tần suất (rate_limit), realtime.
database/   MongoDB (người dùng, bài kiểm tra, bài nộp, kết quả…) và tạo index.
data/       Kho tri thức nguồn.   scripts/  Công cụ vận hành.   eval/  Đánh giá RAG.   tests/  pytest.
```

Ghi chú bảo mật chính: đáp án không bao giờ gửi tới trình duyệt khi làm bài; server chấm điểm.
Với **bài kiểm tra** (mode `test`) server giữ giờ bắt đầu và từ chối bài nộp quá hạn.
Việc khóa tab trên web chỉ là *phát hiện + cảnh báo + tự nộp sau 3 lần rời tab*, không thể khóa tuyệt đối.

## Yêu cầu

Python 3.11+ (đã chạy với 3.13/3.14), Node.js 20+, một MongoDB (Atlas hoặc local), khóa Gemini API.

## Cài đặt và chạy

### 1. Backend

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows PowerShell   (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt -r requirements-api.txt
copy .env.example .env            # (Linux/macOS: cp)  rồi điền MONGO_URI, GEMINI_API_KEY, SESSION_SECRET
uvicorn api_server:app --host 127.0.0.1 --port 8000
```

### 2. Frontend

```bash
cd frontend
copy .env.example .env.local      # API_URL mặc định http://127.0.0.1:8000
npm install
npm run dev                       # http://localhost:3000
```

Production: `npm run build && npm start`, đặt `COOKIE_SECURE=true` khi chạy sau HTTPS.

### 3. Tài khoản quản trị đầu tiên

Đăng ký một tài khoản trên web, rồi từ thư mục gốc:

```bash
python scripts/bootstrap_admin.py
```

Admin tạo tài khoản giáo viên trong trang Quản trị.

## Biến môi trường

| Biến | Bắt buộc | Ý nghĩa |
|---|---|---|
| `MONGO_URI` | có | Chuỗi kết nối MongoDB |
| `GEMINI_API_KEY` | có | Embedding (và LLM nếu `LLM_PROVIDER=gemini`) |
| `SESSION_SECRET` | có | Khóa ký token, ≥ 32 ký tự; thiếu/ngắn thì server không khởi động |
| `LLM_PROVIDER`, `ANTHROPIC_API_KEY`, `LLM_MODEL`, `LLM_FAST_MODEL` | không | Chọn nhà cung cấp LLM |
| `YOUTUBE_API_KEY` | không | Gợi ý video |
| `DOC_TOPIC_CHECK` | không | `on`/`off`: chặn tài liệu không phải lịch sử Việt Nam |
| `RAG_TOPIC_CHECK` | không | `gray`/`always`/`off`: chặn câu hỏi ngoài chủ đề |
| `MAX_PRIVATE_DOCS_PER_STUDENT` | không | Hạn mức tài liệu riêng của học sinh (mặc định 10) |
| `API_URL`, `COOKIE_SECURE` | frontend | Xem `frontend/.env.example` |

## Giới hạn tần suất

Đăng nhập (8 lần/5 phút/email), đăng ký, chat (20/phút/người dùng), tải PDF, tạo đề bằng AI.
Bộ đếm nằm trong bộ nhớ một tiến trình; chạy nhiều worker thì mỗi worker đếm riêng (nên chuyển sang Redis).

## Kiểm thử

```bash
python -m pytest tests -q        # backend, chạy offline (Mongo/LLM được giả)
cd frontend && npx tsc --noEmit && npm run build
```

CI (GitHub Actions) chạy cả hai khi push / pull request.

## Nguồn dữ liệu

Dòng thời gian mở rộng từ Wikipedia "Timeline of Vietnamese history" (CC BY-SA 4.0) và phần giới thiệu
sự kiện lấy từ Wikipedia tiếng Việt (CC BY-SA 4.0). Bản đồ dựa trên Natural Earth (phạm vi công cộng).
