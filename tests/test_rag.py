"""Test pipeline RAG: cổng liên quan, nhánh trả lời, câu hỏi nối tiếp, cá nhân hóa."""
import pytest

from backend.rag import relevance, youtube
from backend.rag.answer import Turn, answer_question
from backend.rag.nlu import analyze_query
from tests.conftest import FakeKB, doc

TRAN = doc("Trần Hưng Đạo chỉ huy quân dân Đại Việt kháng chiến chống quân Nguyên Mông năm 1288.", page=4)


def signals(query, docs):
    return relevance.gate_signals(docs, query, analyze_query(query))


# ============================================================ cổng liên quan
def test_confident_question_does_not_call_llm(llm):
    ok, reason = relevance.decide(signals("Trần Hưng Đạo kháng chiến chống quân Nguyên", [(TRAN, 0.4)]),
                                  "Trần Hưng Đạo kháng chiến chống quân Nguyên", mode="gray")
    assert (ok, reason) == (True, "confident")
    assert llm.prompts == []


def test_name_words_do_not_count_as_keyword_matches():
    hcm = doc("Chủ tịch Hồ Chí Minh đọc Tuyên ngôn Độc lập.")
    s = signals("Thành phố Hồ Chí Minh có quán cà phê nào đẹp?", [(hcm, 0.5)])
    assert s["matched"] == 0 and s["alias_hits"] == 1


def test_far_distance_is_blocked_without_llm(llm):
    assert relevance.decide(signals("Trần Hưng Đạo", [(TRAN, 0.9)]), "Trần Hưng Đạo") == (False, "distance")
    assert llm.prompts == []


def test_alias_only_question_must_pass_topic_check(llm):
    hcm = doc("Chủ tịch Hồ Chí Minh đọc Tuyên ngôn Độc lập.")
    query = "Thành phố Hồ Chí Minh có quán cà phê nào đẹp?"
    llm.json_reply = {"is_history": False}
    assert relevance.decide(signals(query, [(hcm, 0.5)]), query, mode="gray") == (False, "topic_block")
    llm.json_reply = {"is_history": True}
    relevance._question_cache.clear()
    assert relevance.decide(signals(query, [(hcm, 0.5)]), query, mode="gray") == (True, "topic_ok")


def test_mode_off_skips_topic_check(llm):
    hcm = doc("Chủ tịch Hồ Chí Minh đọc Tuyên ngôn Độc lập.")
    query = "Hồ Chí Minh có quán cà phê nào?"
    assert relevance.decide(signals(query, [(hcm, 0.7)]), query, mode="off") == (True, "pass_no_topic_check")


def test_malformed_classifier_reply_fails_closed(llm):
    llm.json_reply = {"is_history": "có"}
    assert relevance.is_history_question("abc") is False
    with pytest.raises(ValueError):
        relevance.is_history_question("abcd", raise_on_error=True)


def test_document_sample_is_spread_and_bounded(llm):
    pages = [doc(f"trang {i} " + "x" * 2000) for i in range(30)] + [doc("   ")]
    text = relevance.sample_document_text(pages)
    assert text.count("---") == relevance.DOC_SAMPLE_PAGES - 1
    assert "trang 0" in text and "trang 29" in text
    assert relevance.is_history_document([doc("")]) is False


# ============================================================ nhánh trả lời
def test_relevant_question_is_answered_from_documents_with_one_search(llm):
    kb = FakeKB([(TRAN, 0.4)])
    result = answer_question(kb, "Trần Hưng Đạo kháng chiến chống quân Nguyên thế nào?")
    assert result.kind == "rag"
    assert result.sources == ["gt.pdf (trang 5)"]
    assert len(kb.search_calls) == 1  # trước đây tìm vector 2 lần cho mỗi câu hỏi
    assert "NỘI DUNG TÀI LIỆU" in llm.prompts[-1]


def test_off_topic_question_is_refused_without_youtube(llm, monkeypatch):
    monkeypatch.setattr(youtube, "search_videos", lambda q: pytest.fail("không được gọi YouTube"))
    llm.json_reply = {"is_history": False}
    result = answer_question(FakeKB(), "Cách nấu phở bò ngon?")
    assert result.kind == "off_topic"


def test_history_question_not_in_documents_gets_videos(llm, monkeypatch):
    monkeypatch.setattr(youtube, "search_videos", lambda q: [{"title": "v", "url": "https://youtube.com/watch?v=1"}])
    result = answer_question(FakeKB(), "Kim tự tháp Ai Cập được xây thế nào?")
    assert result.kind == "videos" and result.videos


def test_infrastructure_error_is_reported_not_sent_to_youtube(llm):
    kb = FakeKB()
    kb.fail = RuntimeError("429 RESOURCE_EXHAUSTED")
    result = answer_question(kb, "Trần Hưng Đạo là ai?")
    assert result.kind == "error" and "thử lại" in result.text


def test_time_hint_is_returned(llm, monkeypatch):
    monkeypatch.setattr(youtube, "search_videos", lambda q: [])
    result = answer_question(FakeKB([(TRAN, 0.4)]), "")
    assert result.text  # câu rỗng
    result = answer_question(FakeKB([(TRAN, 0.95)]), "Năm 1288 có sự kiện gì?")
    assert result.time_hint == {"years": [1288]}


# ============================================================ câu hỏi nối tiếp + cá nhân hóa
def test_follow_up_question_is_rewritten_before_searching(llm):
    llm.text_reply = lambda p: "Trần Hưng Đạo mất năm nào?" if "CÂU HỎI MỚI" in p else "Năm 1300."
    kb = FakeKB([(TRAN, 0.4)])
    history = [Turn("user", "Trần Hưng Đạo là ai?"), Turn("assistant", "Ông là danh tướng nhà Trần.")]
    result = answer_question(kb, "Ông ấy mất năm nào?", history=history)
    assert result.question_used == "Trần Hưng Đạo mất năm nào?"
    assert kb.search_calls[0][0].startswith("Trần Hưng Đạo mất năm nào?")
    assert "HỘI THOẠI TRƯỚC ĐÓ" in llm.prompts[-1]


def test_rewrite_failure_falls_back_to_original_question(llm):
    llm.fail = RuntimeError("mất mạng")
    result = answer_question(FakeKB(), "Ông ấy là ai?", history=[Turn("user", "Lê Lợi")])
    assert result.question_used == "Ông ấy là ai?"


def test_learner_note_goes_into_the_prompt(llm):
    answer_question(FakeKB([(TRAN, 0.4)]), "Trần Hưng Đạo kháng chiến chống quân Nguyên thế nào?",
                    learner_note="Học sinh này thường làm sai Nhà Trần.")
    assert "Học sinh này thường làm sai Nhà Trần." in llm.prompts[-1]


# ============================================================ định dạng câu trả lời
def test_markdown_is_removed_from_answers():
    from backend.rag.answer import to_plain_text

    raw = ("**Đảng Cộng sản Việt Nam ra đời năm 1930** (*tháng 2*).\n\n---\n\n### 📚 **Mở rộng:**\n\n"
           "* **Mốc thời gian:**\n    * **1911:** đi tìm đường cứu nước.\n- Ý nghĩa: 3 * 4 = 12")
    assert to_plain_text(raw) == (
        "Đảng Cộng sản Việt Nam ra đời năm 1930 (tháng 2).\n\nMở rộng:\n\n"
        "• Mốc thời gian:\n   – 1911: đi tìm đường cứu nước.\n• Ý nghĩa: 3 * 4 = 12"
    )


def test_answers_are_cleaned_and_prompt_forbids_markdown(llm):
    llm.text_reply = "**Năm 1288.**"
    result = answer_question(FakeKB([(TRAN, 0.4)]), "Trần Hưng Đạo kháng chiến chống quân Nguyên thế nào?")
    assert result.text == "Năm 1288."
    assert "KHÔNG dùng Markdown" in llm.prompts[-1]


# ============================================================ tài liệu không có câu trả lời
def test_llm_saying_not_in_documents_falls_back_to_videos(llm, monkeypatch):
    monkeypatch.setattr(youtube, "search_videos", lambda q: [{"title": "Nhà Trần", "url": "https://youtube.com/watch?v=1"}])
    llm.text_reply = "KHONG_CO_TRONG_TAI_LIEU"
    result = answer_question(FakeKB([(TRAN, 0.4)]), "Trần Hưng Đạo kháng chiến chống quân Nguyên thế nào?")
    assert result.kind == "videos" and result.videos
    assert result.sources == []  # không hiện nguồn của tài liệu không dùng tới
    assert result.debug["reason"] == "not_in_documents"


def test_short_abstain_sentence_is_also_detected(llm, monkeypatch):
    monkeypatch.setattr(youtube, "search_videos", lambda q: [])
    llm.text_reply = "Tài liệu không có thông tin về chiến thắng Bạch Đằng năm 938 để trả lời câu hỏi này."
    result = answer_question(FakeKB([(TRAN, 0.4)]), "Trần Hưng Đạo kháng chiến chống quân Nguyên thế nào?")
    assert result.kind == "videos" and "chưa đề cập" in result.text


def test_long_partial_answer_is_kept(llm):
    llm.text_reply = "Trần Hưng Đạo chỉ huy kháng chiến năm 1288. " * 8 + "Tài liệu không đề cập năm sinh của ông."
    result = answer_question(FakeKB([(TRAN, 0.4)]), "Trần Hưng Đạo kháng chiến chống quân Nguyên thế nào?")
    assert result.kind == "rag" and result.sources
