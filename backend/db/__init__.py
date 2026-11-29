"""Lớp truy cập MongoDB. Mỗi file phụ trách một nhóm collection:

    mongo.py       kết nối + tạo index
    users.py       tài khoản
    exams.py       bài kiểm tra / luyện tập do giáo viên giao, giờ bắt đầu làm bài
    results.py     điểm từng lượt làm bài, đáp án từng câu (để phân tích chủ đề yếu)
    chats.py       lịch sử trò chuyện với trợ lý AI
    documents.py   danh sách tài liệu PDF đã nạp vào kho tri thức
    gaps.py        câu hỏi kho tài liệu chưa trả lời được (để giáo viên bổ sung)
    video_notes.py ghi chú tạo từ video YouTube + danh sách kênh tin cậy
    audit.py       nhật ký thao tác quản trị
"""
