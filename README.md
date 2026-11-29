# Sử Việt — trợ lý học lịch sử Việt Nam

Ứng dụng học lịch sử Việt Nam: dòng thời gian, thư viện (nhân vật, địa danh, câu chuyện, bộ sưu tập),
trợ lý AI trả lời dựa trên tài liệu (RAG), luyện tập và bài kiểm tra do giáo viên giao.

## Kiến trúc

```
frontend/              Next.js 16 (App Router, React 19, Tailwind v4). Chỉ máy chủ Next gọi API Python.
backend/               FastAPI
  main.py              tạo app, gắn router
  config.py            mọi biến môi trường (.env) đọc ở đây
  security.py          băm mật khẩu (Argon2), token JWT, kiểm tra email/mật khẩu
  deps.py              current_user, require_roles(...)
  db/                  MongoDB: users, exams, results, chats, documents, audit
  rag/                 trợ lý AI: nlu → store (Chroma) → relevance (cổng liên quan) → answer
  services/            chấm bài, quy tắc bài, soạn đề bằng AI, chủ đề, cá nhân hóa, thống kê, hàng đợi PDF
  routers/             các endpoint HTTP (auth, chat, documents, quizzes, teacher, manage, admin...)
data/   Kho tri thức nguồn.   scripts/  Công cụ vận hành.   eval/  Đánh giá RAG.   tests/  pytest.
```

Mỗi thư mục trong `backend/` có `__init__.py` mô tả các file bên trong; `backend/rag/__init__.py`
vẽ luồng xử lý một câu hỏi từ đầu đến cuối.

Ghi chú bảo mật chính: đáp án không bao giờ gửi tới trình duyệt khi làm bài; server chấm điểm.
Với **bài kiểm tra** (mode `test`) server giữ giờ bắt đầu và từ chối bài nộp quá hạn.
Việc khóa tab trên web chỉ là *phát hiện + cảnh báo + tự nộp sau 3 lần rời tab*, không thể khóa tuyệt đối.

## Cá nhân hóa

- Mỗi câu hỏi được xếp vào một **giai đoạn lịch sử** (`backend/services/topics.py`): AI chọn khi soạn đề,
  câu tự soạn thì hệ thống tự đoán theo từ khóa và năm.
- Kết quả từng câu được lưu theo giai đoạn → `GET /api/me/progress` trả tỉ lệ đúng, **chủ đề yếu**
  và câu hỏi gợi ý; trang admin xem được chủ đề yếu của từng học sinh.
- Trợ lý AI **nhớ ngữ cảnh** theo cuộc trò chuyện (`chat_id`): câu hỏi nối tiếp ("ông ấy mất năm nào?")
  được viết lại thành câu độc lập trước khi tìm tài liệu; prompt có thêm ghi chú về chủ đề học sinh hay sai.

## Yêu cầu

Python 3.11+ (đã chạy với 3.13/3.14), Node.js 20+, một MongoDB (Atlas hoặc local), khóa Gemini API.

## Cài đặt và chạy

### 1. Backend

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows PowerShell   (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt          # thêm -r requirements-dev.txt để chạy test
copy .env.example .env            # (Linux/macOS: cp)  rồi điền MONGO_URI, GEMINI_API_KEY, SESSION_SECRET
uvicorn backend.main:app --host 127.0.0.1 --port 8000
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
| `VIDEO_MODEL` | không | Model Gemini đọc video (mặc định `gemini-2.5-flash`) |
| `DOC_TOPIC_CHECK` | không | `on`/`off`: chặn tài liệu không phải lịch sử Việt Nam |
| `RAG_TOPIC_CHECK` | không | `gray`/`always`/`off`: chặn câu hỏi ngoài chủ đề |
| `MAX_PRIVATE_DOCS_PER_STUDENT` | không | Hạn mức tài liệu riêng của học sinh (mặc định 10) |
| `MONGO_DB` | không | Tên database (mặc định `history_ai_assistant`) |
| `API_URL`, `COOKIE_SECURE` | frontend | Xem `frontend/.env.example` |

## Bổ sung tri thức khi tài liệu chưa có câu trả lời

Khi tài liệu không trả lời được, trợ lý gợi ý video YouTube và hệ thống **không dừng ở đó**:

1. **Ghi nhận câu hỏi** (`knowledge_gaps`): giáo viên xem `GET /api/manage/gaps`, gộp theo giai đoạn,
   để biết nên bổ sung giáo trình ở đâu.
2. **Học từ video**: học sinh bấm "Học từ video này" (`POST /api/videos/{id}/learn`). Gemini xem video
   (video công khai, ≤ 30 phút) và tạo ghi chú gồm dữ kiện kèm phút:giây. Học sinh đó **dùng được ngay**;
   câu trả lời dựa trên ghi chú này được gắn nhãn "chưa được giáo viên kiểm duyệt".
3. **Giáo viên duyệt** (`/api/manage/videos`): duyệt (có thể sửa ghi chú) → vào kho chung cho mọi người;
   từ chối kèm lý do → gỡ khỏi kho, học sinh được báo lý do. Video từ **kênh tin cậy**
   (`/api/manage/channels`) tự vào kho chung, không cần duyệt từng video.

| Mức tin cậy | Nguồn | Ai dùng được |
|---|---|---|
| Đã kiểm duyệt | PDF giáo viên tải lên, ghi chú video đã duyệt / từ kênh tin cậy | Mọi người |
| Chưa kiểm duyệt | Ghi chú video học sinh vừa thêm | Chỉ người đã yêu cầu (có nhãn) |
| Riêng | PDF học sinh tự tải lên | Chủ sở hữu |

Trợ lý luôn thử trả lời bằng nguồn đã kiểm duyệt trước; ghi chú chưa duyệt chỉ được dùng khi
nguồn đã kiểm duyệt không đủ (xem `backend/rag/answer.py`, `backend/services/video_notes.py`).

## Nâng cấp từ phiên bản cũ

Không cần chuyển dữ liệu thủ công: tên collection MongoDB giữ nguyên, và lần khởi động đầu tiên
backend tự chép danh sách tài liệu từ `chroma_db/indexed_files.json` sang collection `documents`.
Câu hỏi cũ có chủ đề "Lịch sử" được tự xếp lại giai đoạn khi chấm bài.

## Giới hạn tần suất

Đăng nhập (8 lần/5 phút/email), đăng ký, chat (20/phút/người dùng), tải PDF, tạo đề bằng AI.
Bộ đếm (và hàng đợi nạp PDF) nằm trong bộ nhớ một tiến trình; chạy nhiều worker thì mỗi worker đếm riêng (nên chuyển sang Redis).

## Kiểm thử

```bash
python -m pytest tests -q        # backend, chạy offline (mongomock + LLM/kho vector giả)
cd frontend && npx tsc --noEmit && npm run build
```

CI (GitHub Actions) chạy cả hai khi push / pull request.

## Nguồn dữ liệu

Dòng thời gian mở rộng từ Wikipedia "Timeline of Vietnamese history" (CC BY-SA 4.0) và phần giới thiệu
sự kiện lấy từ Wikipedia tiếng Việt (CC BY-SA 4.0). Bản đồ dựa trên Natural Earth (phạm vi công cộng).
