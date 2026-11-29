"""Trợ lý AI trả lời dựa trên tài liệu (RAG). Luồng xử lý một câu hỏi:

    câu hỏi (+ lịch sử trò chuyện)
      │
      ├─ answer.condense_question  viết lại câu hỏi nối tiếp thành câu độc lập ("ông ấy" -> tên người)
      ├─ nlu.analyze_query         tìm alias, năm/thế kỷ; mở rộng câu truy vấn
      ├─ store.KnowledgeBase.search tìm các đoạn nhỏ gần nhất trong Chroma (chỉ tài liệu người này được xem)
      ├─ relevance.decide          cổng liên quan: khoảng cách + từ khóa + alias + (LLM kiểm tra chủ đề)
      │
      ├─ liên quan  -> answer.generate_answer   lấy đoạn cha, gửi LLM kèm nguồn trích dẫn
      │                  └─ LLM báo "tài liệu không có thông tin" -> xử lý như nhánh dưới
      └─ không      -> câu hỏi lịch sử?  có  -> gợi ý video YouTube
                                         không -> từ chối lịch sự

Các module:
    llm.py        gọi Gemini hoặc Claude (chọn bằng LLM_PROVIDER)
    nlu.py        xử lý ngôn ngữ không dùng LLM
    scope.py      bộ lọc kho chung / kho riêng
    store.py      Chroma + docstore: nạp, tìm, xóa tài liệu
    relevance.py  cổng liên quan và bộ phân loại chủ đề
    youtube.py    tìm video gợi ý
    answer.py     ghép tất cả thành answer_question()
"""
