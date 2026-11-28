"""Test lớp chọn nhà cung cấp LLM (Gemini / Claude) bằng thư viện giả, chạy offline."""
import os
import sys
import types
import unittest
from unittest import mock

from core import llm_provider as lp


class FakeAnthropic:
    last = None

    def __init__(self, api_key=None, timeout=None):
        FakeAnthropic.last = self
        self.api_key = api_key
        self.calls = []
        self.messages = self

    # Chữ ký giống SDK thật: KHÔNG có `temperature` (truyền vào sẽ ném TypeError như ngoài đời).
    def create(self, *, model, max_tokens, messages, system=None, stop_sequences=None, tools=None):
        kw = {"model": model, "max_tokens": max_tokens, "messages": messages}
        self.calls.append(kw)
        text = '```json\n{"is_history": true}\n```' if "JSON" in kw["messages"][0]["content"] else "Xin chào"
        return types.SimpleNamespace(content=[
            types.SimpleNamespace(type="thinking", text="bỏ qua"),
            types.SimpleNamespace(type="text", text=text),
        ])


def fake_genai():
    calls = []

    class Models:
        def generate_content(self, model, contents, config):
            calls.append({"model": model, "contents": contents, "config": config})
            return types.SimpleNamespace(text='{"is_history": false}')

    class Client:
        def __init__(self, api_key=None):
            self.api_key = api_key
            self.models = Models()

    google = types.ModuleType("google")
    genai = types.ModuleType("google.genai")
    genai.Client = Client
    gtypes = types.ModuleType("google.genai.types")
    gtypes.GenerateContentConfig = lambda **kw: kw
    genai.types = gtypes
    google.genai = genai
    return {"google": google, "google.genai": genai, "google.genai.types": gtypes}, calls


class ProviderTests(unittest.TestCase):
    def setUp(self):
        lp._clients.clear()

    def env(self, **kw):
        base = {"LLM_PROVIDER": "", "LLM_MODEL": "", "LLM_FAST_MODEL": "", "GEMINI_API_KEY": "", "ANTHROPIC_API_KEY": ""}
        base.update(kw)
        return mock.patch.dict(os.environ, base)

    def test_default_is_gemini_with_current_model(self):
        with self.env():
            self.assertEqual(lp.provider(), "gemini")
            self.assertEqual(lp.model_name(), "gemini-2.5-flash")

    def test_anthropic_defaults_and_overrides(self):
        with self.env(LLM_PROVIDER="Anthropic"):
            self.assertEqual(lp.model_name(), "claude-sonnet-5-5")
            self.assertEqual(lp.model_name(fast=True), "claude-haiku-5-5")
        with self.env(LLM_PROVIDER="anthropic", LLM_MODEL="m1", LLM_FAST_MODEL="m2"):
            self.assertEqual((lp.model_name(), lp.model_name(fast=True)), ("m1", "m2"))

    def test_invalid_provider_is_a_clear_error(self):
        with self.env(LLM_PROVIDER="openai"):
            with self.assertRaises(RuntimeError) as ctx:
                lp.provider()
        self.assertIn("LLM_PROVIDER", str(ctx.exception))

    def test_missing_key_is_a_clear_error(self):
        with self.env(LLM_PROVIDER="anthropic"), mock.patch.dict(sys.modules, {"anthropic": types.SimpleNamespace(Anthropic=FakeAnthropic)}):
            with self.assertRaises(RuntimeError) as ctx:
                lp.generate_text("hi")
        self.assertIn("ANTHROPIC_API_KEY", str(ctx.exception))

    def test_anthropic_text_joins_only_text_blocks(self):
        with self.env(LLM_PROVIDER="anthropic", ANTHROPIC_API_KEY="k"), \
             mock.patch.dict(sys.modules, {"anthropic": types.SimpleNamespace(Anthropic=FakeAnthropic)}):
            out = lp.generate_text("chào", temperature=0.4)
        self.assertEqual(out, "Xin chào")
        call = FakeAnthropic.last.calls[0]
        self.assertEqual(call["model"], "claude-sonnet-5-5")
        self.assertNotIn("temperature", call)

    def test_anthropic_json_parses_code_fence_and_uses_fast_model(self):
        with self.env(LLM_PROVIDER="anthropic", ANTHROPIC_API_KEY="k"), \
             mock.patch.dict(sys.modules, {"anthropic": types.SimpleNamespace(Anthropic=FakeAnthropic)}):
            data = lp.generate_json("phân loại", fast=True)
        self.assertEqual(data, {"is_history": True})
        self.assertEqual(FakeAnthropic.last.calls[0]["model"], "claude-haiku-5-5")

    def test_gemini_path_uses_json_mime_type(self):
        stubs, calls = fake_genai()
        with self.env(GEMINI_API_KEY="g"), mock.patch.dict(sys.modules, stubs):
            data = lp.generate_json("câu hỏi")
        self.assertEqual(data, {"is_history": False})
        self.assertEqual(calls[0]["model"], "gemini-2.5-flash")
        self.assertEqual(calls[0]["config"], {"response_mime_type": "application/json"})


if __name__ == "__main__":
    unittest.main()
