"""Kho tri thức: Chroma (vector của đoạn NHỎ) + docstore (đoạn LỚN, gọi là đoạn cha).

Vì sao hai cỡ đoạn (Parent Document Retrieval)?
    - Đoạn nhỏ (300 ký tự) cho vector chính xác, tìm đúng chỗ nhắc tới câu hỏi.
    - Đoạn cha (2000 ký tự) chứa đủ ngữ cảnh để LLM trả lời.
    Tìm bằng đoạn nhỏ, rồi đưa đoạn cha tương ứng (qua metadata "doc_id") cho LLM.

Thư viện nặng (langchain, chroma, google) chỉ được import bên trong hàm,
để các phần khác (và test) dùng được module này mà không cần cài chúng.
"""
import hashlib
import logging
import threading
import time
from pathlib import Path
from typing import Any, Iterable, Optional

from backend.config import settings
from backend.rag.scope import PRIVATE_SCOPE, VIDEO_PENDING_SCOPE, file_filter, visible_filter

log = logging.getLogger(__name__)

EMBEDDING_MODEL = "gemini-embedding-001"
COLLECTION_NAME = "parent_child_chunks"
PARENT_CHUNK, PARENT_OVERLAP = 2000, 200
CHILD_CHUNK, CHILD_OVERLAP = 300, 50
SEARCH_K = 4  # số đoạn nhỏ lấy về cho mỗi câu hỏi
BATCH_PAGES = 10  # số trang nhúng mỗi lô khi nạp PDF


# ------------------------------------------------------------ đọc file PDF
def file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_pdf_pages(path: str, display_name: Optional[str] = None) -> list:
    """Đọc PDF thành một Document mỗi trang; metadata["source"] = tên file hiển thị.

    File tải lên được lưu tạm với tên ngẫu nhiên, nên phải đặt lại tên hiển thị,
    nếu không nguồn trích dẫn sẽ là tên file tạm (và lộ đường dẫn trên máy chủ).
    """
    from langchain_community.document_loaders import PyPDFLoader

    pages = PyPDFLoader(path).load()
    name = display_name or Path(path).name
    for page in pages:
        page.metadata["source"] = name
    return pages


# ------------------------------------------------------------ tạo kho
def create_vector_store(persist_directory: str):
    from langchain_chroma import Chroma
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    embeddings = GoogleGenerativeAIEmbeddings(model=EMBEDDING_MODEL, google_api_key=settings.gemini_api_key)
    return Chroma(collection_name=COLLECTION_NAME, persist_directory=persist_directory, embedding_function=embeddings)


def create_retriever(vector_store, docstore_directory: str):
    from langchain_classic.retrievers import ParentDocumentRetriever
    from langchain_classic.storage import LocalFileStore, create_kv_docstore
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    return ParentDocumentRetriever(
        vectorstore=vector_store,
        docstore=create_kv_docstore(LocalFileStore(docstore_directory)),
        parent_splitter=RecursiveCharacterTextSplitter(chunk_size=PARENT_CHUNK, chunk_overlap=PARENT_OVERLAP),
        child_splitter=RecursiveCharacterTextSplitter(chunk_size=CHILD_CHUNK, chunk_overlap=CHILD_OVERLAP),
    )


def _is_quota_error(exc: Exception) -> bool:
    text = str(exc)
    return "RESOURCE_EXHAUSTED" in text or "429" in text


class KnowledgeBase:
    """Gói vector store + retriever, cung cấp đúng các thao tác hệ thống cần."""

    def __init__(self, vector_store, retriever):
        self.vector_store = vector_store
        self.retriever = retriever

    # ---------------------------------------------------- tìm kiếm
    def search(self, query: str, owner_id: Optional[str] = None, k: int = SEARCH_K,
               video_ids: Iterable[str] = ()) -> list[tuple[Any, float]]:
        """Các đoạn nhỏ gần câu hỏi nhất, kèm khoảng cách (càng nhỏ càng gần).

        Chỉ xét tài liệu người này được xem: kho chung + kho riêng của họ
        + ghi chú video chưa duyệt có video_id trong `video_ids` (những video chính họ đã yêu cầu).
        """
        flt = visible_filter(owner_id, video_ids)
        kwargs = {"filter": flt} if flt else {}
        return self.vector_store.similarity_search_with_score(query, k=k, **kwargs)

    def parents_of(self, children: list[tuple[Any, float]]) -> list:
        """Đoạn cha của các đoạn nhỏ, giữ thứ tự tìm được, bỏ trùng.

        Làm giống hệt ParentDocumentRetriever nhưng dùng lại kết quả tìm kiếm đã có,
        nên mỗi câu hỏi chỉ tốn MỘT lượt embedding thay vì hai.
        """
        ids: list[str] = []
        for doc, _distance in children:
            doc_id = (getattr(doc, "metadata", None) or {}).get("doc_id")
            if doc_id and doc_id not in ids:
                ids.append(doc_id)
        if not ids:
            return []
        return [d for d in self.retriever.docstore.mget(ids) if d is not None]

    # ---------------------------------------------------- nạp
    def add_documents(self, documents: list, batch_size: int = BATCH_PAGES, max_retries: int = 5) -> None:
        """Nạp theo lô. Chạm quota embedding (429) thì chờ 30s, 60s, ... rồi thử lại lô đó.

        Lô bị lỗi chưa được ghi vào kho nên thử lại không tạo dữ liệu trùng.
        """
        total = len(documents)
        for start in range(0, total, batch_size):
            batch = documents[start:start + batch_size]
            for attempt in range(1, max_retries + 1):
                try:
                    self.retriever.add_documents(batch)
                    break
                except Exception as exc:  # noqa: BLE001
                    if not _is_quota_error(exc) or attempt == max_retries:
                        raise
                    wait = 30 * attempt
                    log.warning("Hết quota embedding, chờ %ss rồi thử lại (%d/%d)", wait, attempt, max_retries)
                    time.sleep(wait)
            log.info("Đã nạp %d/%d trang", min(start + batch_size, total), total)

    # ---------------------------------------------------- xóa
    def delete_file(self, owner_id: Optional[str], file_hash: str, source_name: Optional[str] = None) -> int:
        """Xóa các đoạn nhỏ (Chroma) và đoạn cha (docstore) của một file trong một kho.

        source_name: tài liệu nạp trước khi có metadata file_hash chỉ tìm được theo tên nguồn.
        Trả về số đoạn nhỏ đã xóa.
        """
        filters = [file_filter(owner_id, file_hash)]
        if source_name and owner_id is None:
            filters.append({"$and": [{"source": source_name}, {"scope": {"$nin": [PRIVATE_SCOPE, VIDEO_PENDING_SCOPE]}}]})
        for where in filters:
            found = self.vector_store.get(where=where)
            if found["ids"]:
                self.vector_store.delete(ids=found["ids"])
                parent_ids = sorted({m["doc_id"] for m in found["metadatas"] if m and m.get("doc_id")})
                if parent_ids:
                    self.retriever.docstore.mdelete(parent_ids)
                return len(found["ids"])
        return 0


    # ---------------------------------------------------- ghi chú video
    def delete_video(self, video_id: str) -> int:
        """Xóa mọi đoạn (con + cha) của ghi chú một video."""
        found = self.vector_store.get(where={"video_id": video_id})
        if not found["ids"]:
            return 0
        self.vector_store.delete(ids=found["ids"])
        parent_ids = sorted({m["doc_id"] for m in found["metadatas"] if m and m.get("doc_id")})
        if parent_ids:
            self.retriever.docstore.mdelete(parent_ids)
        return len(found["ids"])

    def set_video_scope(self, video_id: str, scope: str) -> int:
        """Đổi mức tin cậy của ghi chú video (vd. "video_pending" -> "video" khi giáo viên duyệt).

        Chỉ sửa metadata, KHÔNG nhúng lại, nên không tốn lượt embedding.
        Sửa cả đoạn con (Chroma, dùng để lọc) lẫn đoạn cha (docstore, dùng để ghi nguồn).
        """
        found = self.vector_store.get(where={"video_id": video_id})
        if not found["ids"]:
            return 0
        metadatas = [{**(m or {}), "scope": scope} for m in found["metadatas"]]
        self.vector_store._collection.update(ids=found["ids"], metadatas=metadatas)
        parent_ids = sorted({m["doc_id"] for m in metadatas if m.get("doc_id")})
        parents = self.retriever.docstore.mget(parent_ids)
        updated = []
        for parent_id, parent in zip(parent_ids, parents):
            if parent is not None:
                parent.metadata["scope"] = scope
                updated.append((parent_id, parent))
        if updated:
            self.retriever.docstore.mset(updated)
        return len(found["ids"])


# ------------------------------------------------------------ một kho dùng chung cho cả tiến trình
_kb: Optional[KnowledgeBase] = None
_kb_lock = threading.Lock()


def get_knowledge_base() -> KnowledgeBase:
    global _kb
    with _kb_lock:
        if _kb is None:
            vector_store = create_vector_store(str(settings.chroma_dir))
            _kb = KnowledgeBase(vector_store, create_retriever(vector_store, str(settings.parent_store_dir)))
        return _kb


def use_knowledge_base(kb: Optional[KnowledgeBase]) -> None:
    """Thay kho (test dùng kho giả)."""
    global _kb
    _kb = kb
