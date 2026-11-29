"""Cấu hình chung cho test: MongoDB giả (mongomock), kho vector giả, LLM giả.

Chạy:  python -m pytest tests -q        (không cần mạng, MongoDB hay khóa API)
"""
import os
import types
from typing import Any, Optional

import mongomock
import pytest

os.environ.setdefault("SESSION_SECRET", "test-secret-" + "x" * 40)

from backend.config import settings  # noqa: E402
from backend.db import mongo  # noqa: E402
from backend.rag import relevance, store  # noqa: E402
from backend.services import rate_limit  # noqa: E402

settings.session_secret = os.environ["SESSION_SECRET"]
settings.rate_limit_disabled = True


# ------------------------------------------------------------ kho vector giả
def doc(text: str, source: str = "gt.pdf", page: int = 0, **meta: Any):
    return types.SimpleNamespace(page_content=text, metadata={"source": source, "page": page, **meta})


class FakeKB:
    """Giả KnowledgeBase: `docs` là [(đoạn, khoảng cách)], tôn trọng 3 mức tin cậy như Chroma thật
    (bộ lọc thật đã được kiểm tra riêng với Chroma)."""

    ADDED_DISTANCE = 0.4

    def __init__(self, docs=None):
        self.docs = list(docs or [])
        self.search_calls: list[tuple[str, Optional[str]]] = []
        self.added: list = []
        self.deleted: list = []
        self.fail: Optional[Exception] = None

    @staticmethod
    def _visible(meta, owner_id, video_ids):
        scope = meta.get("scope")
        if owner_id is None or scope not in ("private", "video_pending"):
            return True
        if scope == "private":
            return meta.get("owner_id") == owner_id
        return meta.get("video_id") in video_ids

    def search(self, query, owner_id=None, k=4, video_ids=()):
        self.search_calls.append((query, owner_id))
        if self.fail:
            raise self.fail
        visible = [(d, s) for d, s in self.docs if self._visible(d.metadata, owner_id, set(video_ids))]
        return sorted(visible, key=lambda x: x[1])[:k]

    def parents_of(self, children):
        return [d for d, _ in children]

    def add_documents(self, documents, **_):
        self.added.extend(documents)
        self.docs.extend((d, self.ADDED_DISTANCE) for d in documents)

    def delete_file(self, owner_id, file_hash, source_name=None):
        self.deleted.append((owner_id, file_hash))
        return 1

    def delete_video(self, video_id):
        before = len(self.docs)
        self.docs = [(d, s) for d, s in self.docs if d.metadata.get("video_id") != video_id]
        return before - len(self.docs)

    def set_video_scope(self, video_id, scope):
        changed = 0
        for d, _ in self.docs:
            if d.metadata.get("video_id") == video_id:
                d.metadata["scope"] = scope
                changed += 1
        return changed


@pytest.fixture(autouse=True)
def fake_db():
    db = mongomock.MongoClient()["test"]
    mongo.use_database(db)
    mongo.ensure_indexes()
    rate_limit.reset()
    relevance._question_cache.clear()
    yield db
    mongo.use_database(None)


@pytest.fixture
def kb():
    fake = FakeKB()
    store.use_knowledge_base(fake)
    yield fake
    store.use_knowledge_base(None)


@pytest.fixture
def llm(monkeypatch):
    """LLM giả: đặt llm.json_reply / llm.text_reply; xem llm.prompts để kiểm tra prompt."""
    from backend.rag import llm as real

    fake = types.SimpleNamespace(json_reply={"is_history": True}, text_reply="Câu trả lời.", prompts=[], fail=None)

    def generate_json(prompt, fast=False, model=""):
        fake.prompts.append(prompt)
        if fake.fail:
            raise fake.fail
        return fake.json_reply(prompt) if callable(fake.json_reply) else fake.json_reply

    def generate_text(prompt, temperature=0.2, fast=False, model=""):
        fake.prompts.append(prompt)
        if fake.fail:
            raise fake.fail
        return fake.text_reply(prompt) if callable(fake.text_reply) else fake.text_reply

    monkeypatch.setattr(real, "generate_json", generate_json)
    monkeypatch.setattr(real, "generate_text", generate_text)
    return fake


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from backend.main import create_app

    return TestClient(create_app(run_startup=False))


@pytest.fixture
def make_user():
    """make_user("student") -> (user_id, headers có token)."""
    from backend.db import users
    from backend.security import issue_token

    counter = iter(range(10_000))

    def create(role="student", name=None):
        n = next(counter)
        user_id = users.create_user(f"{role}{n}@example.com", "Matkhau123", name or f"{role} {n}", role=role)
        return user_id, {"Authorization": "Bearer " + issue_token(user_id)}

    return create
