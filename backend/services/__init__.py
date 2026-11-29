"""Nghiệp vụ của hệ thống, tách khỏi HTTP để dễ đọc và dễ test.

    topics.py          xếp mỗi câu hỏi vào một giai đoạn lịch sử (chủ đề)
    grading.py         đọc câu hỏi từ MongoDB, tạo đề cho học sinh, chấm điểm
    exam_rules.py      kiểm tra hạn nộp, thời gian làm bài, nội dung câu hỏi khi tạo/sửa bài
    exam_generation.py dùng LLM soạn đề trắc nghiệm từ PDF
    learning.py        cá nhân hóa: chủ đề yếu, câu hỏi gợi ý, ghi chú cho trợ lý AI
    stats.py           các phép tính thống kê dùng cho trang quản trị
    document_jobs.py   hàng đợi nạp PDF chạy nền
    video_notes.py     Gemini đọc video -> ghi chú, 3 mức tin cậy, duyệt / từ chối
    realtime.py        thông báo thời gian thực (Server-Sent Events)
    rate_limit.py      giới hạn tần suất request
"""
