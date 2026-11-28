"""Cách ly tài liệu theo người dùng, kiểm tra bằng Chroma + ParentDocumentRetriever thật (embedding giả)."""
import gc
import sys
import tempfile
import types
import unittest
import warnings

try:
    import dotenv  # noqa: F401  (dùng bản thật nếu có: các thư viện langchain cũng cần nó)
except ImportError:
    _d = types.ModuleType("dotenv")
    _d.load_dotenv = lambda *a, **k: None
    _d.dotenv_values = lambda *a, **k: {}
    sys.modules["dotenv"] = _d
sys.modules.setdefault("core.ytb_process", types.ModuleType("core.ytb_process"))
sys.modules["core.ytb_process"].search_youtube_videos = getattr(
    sys.modules["core.ytb_process"], "search_youtube_videos", lambda q: [])

from core import doc_scope  # noqa: E402
from core import rag_pipeline as rp  # noqa: E402

try:
    from langchain_chroma import Chroma
    from langchain_classic.retrievers import ParentDocumentRetriever
    from langchain_classic.storage import LocalFileStore, create_kv_docstore
    from langchain_core.documents import Document
    from langchain_core.embeddings import DeterministicFakeEmbedding
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    import core.pdf_process as pp
    HAVE_STACK = True
except ImportError:  # thiếu thư viện nặng
    HAVE_STACK = False


def doc(text, **meta):
    return Document(page_content=text * 8, metadata={"source": "f.pdf", "page": 0, **meta})


@unittest.skipUnless(HAVE_STACK, "cần langchain, chromadb, langchain-google-genai")
class IsolationTests(unittest.TestCase):
    def setUp(self):
        warnings.filterwarnings("ignore")
        # Windows giữ khóa file Chroma tới khi tiến trình thoát nên bỏ qua lỗi khi dọn thư mục tạm.
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.dir = self.tmp.name
        self.store = Chroma(collection_name="isolation_test", persist_directory=self.dir + "/chroma",
                            embedding_function=DeterministicFakeEmbedding(size=32))
        self.retriever = ParentDocumentRetriever(
            vectorstore=self.store, docstore=create_kv_docstore(LocalFileStore(self.dir + "/parents")),
            child_splitter=RecursiveCharacterTextSplitter(chunk_size=60, chunk_overlap=0),
            parent_splitter=RecursiveCharacterTextSplitter(chunk_size=200, chunk_overlap=0))
        # tài liệu cũ (không có metadata sở hữu) + tài liệu chung của giáo viên + riêng của A và B
        self.retriever.add_documents([doc("tài liệu cũ chưa có chủ ")])
        self.retriever.add_documents(doc_scope.tag_documents([doc("giáo trình chung của giáo viên ")], file_hash="s1"))
        self.retriever.add_documents(doc_scope.tag_documents([doc("ghi chú riêng của học viên A ")], owner_id="A", file_hash="a1"))
        self.retriever.add_documents(doc_scope.tag_documents([doc("ghi chú riêng của học viên B ")], owner_id="B", file_hash="b1"))

    def tearDown(self):
        self.retriever = self.store = None
        gc.collect()
        self.tmp.cleanup()

    def owners(self, owner_id):
        docs = doc_scope.scoped_retriever(self.retriever, owner_id).invoke("ghi chú tài liệu")
        return {d.metadata.get("owner_id") or "shared" for d in docs}

    def test_each_user_sees_shared_plus_only_their_own(self):
        self.assertEqual(self.owners("A"), {"shared", "A"})
        self.assertEqual(self.owners("B"), {"shared", "B"})
        self.assertEqual(self.owners("C"), {"shared"})

    def test_legacy_documents_without_metadata_stay_visible(self):
        docs = doc_scope.scoped_retriever(self.retriever, "C").invoke("tài liệu cũ chưa có chủ")
        self.assertTrue(any("cũ" in d.page_content for d in docs))

    def test_no_owner_means_no_filter(self):
        self.assertEqual(self.owners(None), {"shared", "A", "B"})

    def test_scoped_retriever_does_not_mutate_the_original(self):
        doc_scope.scoped_retriever(self.retriever, "A")
        self.assertEqual(self.retriever.search_kwargs, {})

    def test_gate_signals_only_look_at_visible_documents(self):
        seen = {}
        orig = self.store.similarity_search_with_score

        def spy(query, k=2, **kw):
            seen.update(kw)
            return orig(query, k=k, **kw)

        self.store.similarity_search_with_score = spy
        rp.gate_signals(self.store, "ghi chú riêng", owner_id="A")
        self.assertEqual(seen["filter"], doc_scope.visible_filter("A"))
        seen.clear()
        rp.gate_signals(self.store, "ghi chú riêng")
        self.assertNotIn("filter", seen)

    def test_manifest_is_per_owner_and_backward_compatible(self):
        pp.mark_file_indexed("h1", "chung.pdf", self.dir)                  # kiểu cũ: khóa = mã băm
        pp.mark_file_indexed("h1", "riêng.pdf", self.dir, owner_id="A")
        self.assertTrue(pp.is_file_indexed("h1", self.dir))
        self.assertTrue(pp.is_file_indexed("h1", self.dir, owner_id="A"))
        self.assertFalse(pp.is_file_indexed("h1", self.dir, owner_id="B"))
        self.assertEqual([d["name"] for d in pp.list_private_documents("A", self.dir)], ["riêng.pdf"])
        self.assertEqual(pp.list_private_documents("B", self.dir), [])

    def test_delete_removes_only_the_owners_file(self):
        pp.mark_file_indexed("a1", "a.pdf", self.dir, owner_id="A")
        pp.mark_file_indexed("b1", "b.pdf", self.dir, owner_id="B")
        self.assertEqual(pp.delete_private_documents(self.store, self.retriever, "B", self.dir, file_hash="a1"), 0)  # không xóa của người khác
        self.assertEqual(pp.delete_private_documents(self.store, self.retriever, "A", self.dir, file_hash="a1"), 1)
        self.assertEqual(self.owners("A"), {"shared"})   # tài liệu riêng của A đã mất
        self.assertEqual(self.owners("B"), {"shared", "B"})  # của B và kho chung còn nguyên
        self.assertEqual(pp.list_private_documents("A", self.dir), [])
        self.assertEqual(len(pp.list_private_documents("B", self.dir)), 1)

    def test_delete_all_for_a_removed_account(self):
        pp.mark_file_indexed("a1", "a.pdf", self.dir, owner_id="A")
        self.assertEqual(pp.delete_private_documents(self.store, self.retriever, "A", self.dir), 1)
        self.assertEqual(self.owners("A"), {"shared"})


class PureTests(unittest.TestCase):
    def test_visible_filter_shape(self):
        self.assertIsNone(doc_scope.visible_filter(None))
        self.assertEqual(doc_scope.visible_filter("u1"),
                         {"$or": [{"owner_id": "u1"}, {"scope": {"$ne": "private"}}]})

    def test_tag_documents(self):
        d = types.SimpleNamespace(metadata={})
        doc_scope.tag_documents([d], owner_id="u1", file_hash="h")
        self.assertEqual(d.metadata, {"file_hash": "h", "owner_id": "u1", "scope": "private"})
        shared = types.SimpleNamespace(metadata={})
        doc_scope.tag_documents([shared], file_hash="h")
        self.assertNotIn("scope", shared.metadata)


if __name__ == "__main__":
    unittest.main()
