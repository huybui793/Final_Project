"""Test lớp chọn nhà cung cấp LLM (Gemini / Claude) bằng thư viện giả, chạy offline."""
import os
import sys
import types
from unittest import mock

import pytest

from backend.rag import llm as lp


class FakeAnthropic:
    last = None

    def __init__(self, api_key=None, timeout=None):
        FakeAnthropic.last = self
        self.calls = []
        self.messages = self

    def create(self, *, model, max_tokens, messages):
        self.calls.append({"model": model, "messages": messages})
        text = '```json\n{"is_history": true}\n```' if "JSON" in messages[0]["content"] else "Xin chào"
        return types.SimpleNamespace(content=[types.SimpleNamespace(type="thinking", text="bỏ qua"),
                                              types.SimpleNamespace(type="text", text=text)])


def fake_genai():
    calls = []

    class Models:
        def generate_content(self, model, contents, config):
            calls.append({"model": model, "config": config})
            return types.SimpleNamespace(text='{"is_history": false}')

    genai = types.ModuleType("google.genai")
    genai.Client = lambda api_key=None: types.SimpleNamespace(models=Models())
    gtypes = types.ModuleType("google.genai.types")
    gtypes.GenerateContentConfig = lambda **kw: kw
    genai.types = gtypes
    google = types.ModuleType("google")
    google.genai = genai
    return {"google": google, "google.genai": genai, "google.genai.types": gtypes}, calls


@pytest.fixture(autouse=True)
def clean_clients():
    lp._clients.clear()
    yield
    lp._clients.clear()


def env(**kw):
    base = {"LLM_PROVIDER": "", "LLM_MODEL": "", "LLM_FAST_MODEL": "", "GEMINI_API_KEY": "", "ANTHROPIC_API_KEY": ""}
    return mock.patch.dict(os.environ, {**base, **kw})


ANTHROPIC = {"anthropic": types.SimpleNamespace(Anthropic=FakeAnthropic)}


def test_defaults_and_overrides():
    with env():
        assert (lp.provider(), lp.model_name()) == ("gemini", "gemini-2.5-flash")
    with env(LLM_PROVIDER="Anthropic"):
        assert (lp.model_name(), lp.model_name(fast=True)) == ("claude-sonnet-5-5", "claude-haiku-5-5")
    with env(LLM_PROVIDER="anthropic", LLM_MODEL="m1", LLM_FAST_MODEL="m2"):
        assert (lp.model_name(), lp.model_name(fast=True)) == ("m1", "m2")


def test_clear_errors_for_bad_provider_or_missing_key():
    with env(LLM_PROVIDER="openai"), pytest.raises(RuntimeError, match="LLM_PROVIDER"):
        lp.provider()
    with env(LLM_PROVIDER="anthropic"), mock.patch.dict(sys.modules, ANTHROPIC), \
            pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        lp.generate_text("hi")


def test_anthropic_text_and_json():
    with env(LLM_PROVIDER="anthropic", ANTHROPIC_API_KEY="k"), mock.patch.dict(sys.modules, ANTHROPIC):
        assert lp.generate_text("chào", temperature=0.4) == "Xin chào"
        assert FakeAnthropic.last.calls[0]["model"] == "claude-sonnet-5-5"
        assert lp.generate_json("phân loại", fast=True) == {"is_history": True}
        assert FakeAnthropic.last.calls[-1]["model"] == "claude-haiku-5-5"


def test_gemini_json_uses_json_mime_type():
    stubs, calls = fake_genai()
    with env(GEMINI_API_KEY="g"), mock.patch.dict(sys.modules, stubs):
        assert lp.generate_json("câu hỏi") == {"is_history": False}
    assert calls[0]["config"] == {"response_mime_type": "application/json"}


def test_parse_json_tolerates_fences_and_extra_text():
    assert lp.parse_json('Đây: {"a": 1} hết') == {"a": 1}
    assert lp.parse_json("```json\n[1, 2]\n```") == [1, 2]
    with pytest.raises(ValueError):
        lp.parse_json("không có json")


def test_youtube_call_sends_the_video_without_json_mode():
    """Request có video YouTube không được bật JSON mode (API v1 từ chối: 400 INVALID_ARGUMENT)."""
    stubs, calls = fake_genai()
    gtypes = stubs["google.genai.types"]
    gtypes.Content = lambda parts: {"parts": parts}
    gtypes.Part = lambda **kw: kw
    gtypes.FileData = lambda file_uri: {"file_uri": file_uri}

    class Models:
        def generate_content(self, model, contents, config=None):
            calls.append({"model": model, "contents": contents, "config": config})
            return types.SimpleNamespace(text='```json\n{"is_history": true, "points": []}\n```')

    stubs["google.genai"].Client = lambda api_key=None: types.SimpleNamespace(models=Models())
    with env(GEMINI_API_KEY="g"), mock.patch.dict(sys.modules, stubs):
        data = lp.generate_json_from_youtube("https://www.youtube.com/watch?v=x", "ghi chú")
    assert data == {"is_history": True, "points": []}
    assert calls[0]["config"] is None
    assert calls[0]["contents"]["parts"][0] == {"file_data": {"file_uri": "https://www.youtube.com/watch?v=x"}}


def test_api_responses_declare_utf8(client):
    res = client.get("/api/me")
    assert res.headers["content-type"] == "application/json; charset=utf-8"
