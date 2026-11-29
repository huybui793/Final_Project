"""Các endpoint HTTP, mỗi file một nhóm. Router chỉ làm 3 việc:
kiểm tra đầu vào -> gọi services/db -> trả về JSON cho frontend.

    auth.py            /api/auth/*, /api/me
    chat.py            /api/chat, /api/chats/*          (trợ lý AI, lịch sử trò chuyện)
    documents.py       /api/documents/*                 (tải PDF vào kho tri thức)
    quizzes.py         /api/quizzes/*, /api/assignments, /api/results, /api/me/progress
    teacher.py         /api/teacher/exams/*             (soạn đề bằng AI, giao bài)
    manage.py          /api/manage/exams/*              (giáo viên sửa/xóa bài của mình)
    knowledge.py       /api/manage/{gaps,videos,channels} (bổ sung kho tri thức, duyệt ghi chú video)
    videos.py          /api/videos/*                    (học sinh "học từ video này")
    admin.py           /api/admin/{overview,users,exams}
    admin_students.py  /api/admin/{students,analytics,insights}
    events.py          /api/events                      (thông báo thời gian thực)
"""
