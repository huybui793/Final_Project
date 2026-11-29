"""Backend Sử Việt (FastAPI).

Cấu trúc thư mục (đọc theo thứ tự này là hiểu được toàn bộ hệ thống):

    config.py      Đọc biến môi trường (.env) ở MỘT chỗ duy nhất.
    security.py    Băm mật khẩu, kiểm tra email/mật khẩu, phát và đọc token JWT.
    deps.py        "Dependency" của FastAPI: lấy người dùng hiện tại, kiểm tra vai trò.
    utils/         Hàm tiện ích nhỏ dùng chung (thời gian).
    db/            Truy cập MongoDB, mỗi file một nhóm dữ liệu (users, exams, results...).
    rag/           Trợ lý AI: hiểu câu hỏi, cổng liên quan, truy xuất, sinh câu trả lời.
    services/      Nghiệp vụ không phụ thuộc HTTP: chấm bài, soạn đề, thống kê, hàng đợi PDF...
    routers/       Các endpoint HTTP; chỉ kiểm tra đầu vào rồi gọi services/db.
    main.py        Tạo ứng dụng FastAPI và gắn các router.
"""
