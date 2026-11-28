import hashlib
import json
import os
import time
from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma
from langchain_classic.retrievers import ParentDocumentRetriever
from langchain_classic.storage import LocalFileStore, create_kv_docstore

from core.doc_scope import PRIVATE_SCOPE, tag_documents  # noqa: F401

load_dotenv()


def load_and_split_pdf(file_path, display_name=None):
    """Đọc PDF theo trang. Gán metadata["source"] là tên file hiển thị.

    PDF upload được lưu ở file tạm nên nếu giữ nguyên đường dẫn gốc,
    nguồn trích dẫn sẽ là tên file tạm (và lộ đường dẫn trên máy chủ).
    """
    loader = PyPDFLoader(file_path)
    documents = loader.load()

    name = display_name or os.path.basename(file_path)
    for doc in documents:
        doc.metadata["source"] = name
    return documents


# ------------------------------------------------------------
# Tránh index trùng cùng một file (mỗi lần add_documents sinh id mới)
# ------------------------------------------------------------

MANIFEST_NAME = "indexed_files.json"


def file_sha256(file_path):
    digest = hashlib.sha256()
    with open(file_path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _manifest_path(persist_directory):
    return os.path.join(persist_directory, MANIFEST_NAME)


def _load_manifest(persist_directory):
    try:
        with open(_manifest_path(persist_directory), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _manifest_key(file_hash, owner_id=None):
    """Tài liệu chung: khóa là mã băm (giữ tương thích bản cũ); tài liệu riêng: "<chủ>:<mã băm>"."""
    return file_hash if owner_id is None else f"{owner_id}:{file_hash}"


def is_file_indexed(file_hash, persist_directory="chroma_db", owner_id=None):
    return _manifest_key(file_hash, owner_id) in _load_manifest(persist_directory)


def _save_manifest(data, persist_directory):
    os.makedirs(persist_directory, exist_ok=True)
    tmp_path = _manifest_path(persist_directory) + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, _manifest_path(persist_directory))


def mark_file_indexed(file_hash, name, persist_directory="chroma_db", owner_id=None):
    data = _load_manifest(persist_directory)
    entry = {"name": name, "indexed_at": time.strftime("%Y-%m-%d %H:%M:%S"), "file_hash": file_hash}
    if owner_id is not None:
        entry["owner_id"] = str(owner_id)
    data[_manifest_key(file_hash, owner_id)] = entry
    _save_manifest(data, persist_directory)


def list_private_documents(owner_id, persist_directory="chroma_db"):
    """Tài liệu riêng của một người dùng, mới nhất trước."""
    rows = [
        {"id": e.get("file_hash"), "name": e.get("name"), "indexed_at": e.get("indexed_at")}
        for e in _load_manifest(persist_directory).values()
        if e.get("owner_id") == str(owner_id) and e.get("file_hash")
    ]
    return sorted(rows, key=lambda r: str(r["indexed_at"]), reverse=True)


def delete_private_documents(vector_store, retriever, owner_id, persist_directory="chroma_db", file_hash=None):
    """Xóa tài liệu riêng của `owner_id` (một file nếu có file_hash, hoặc tất cả).

    Xóa các đoạn con trong Chroma, các đoạn cha trong docstore và mục trong manifest.
    Không bao giờ động tới tài liệu chung hay của người khác. Trả về số file đã xóa.
    """
    owner_id = str(owner_id)
    manifest = _load_manifest(persist_directory)
    keys = [
        k for k, e in manifest.items()
        if e.get("owner_id") == owner_id and (file_hash is None or e.get("file_hash") == file_hash)
    ]
    for key in keys:
        fh = manifest[key]["file_hash"]
        where = {"$and": [{"owner_id": owner_id}, {"file_hash": fh}]}
        found = vector_store.get(where=where)
        if found["ids"]:
            vector_store.delete(ids=found["ids"])
            parent_ids = sorted({m["doc_id"] for m in found["metadatas"] if m and m.get("doc_id")})
            if parent_ids:
                retriever.docstore.mdelete(parent_ids)
        del manifest[key]
    if keys:
        _save_manifest(manifest, persist_directory)
    return len(keys)


def create_vector_store(persist_directory="chroma_db"):
    embeddings = GoogleGenerativeAIEmbeddings(
        model="gemini-embedding-001",
        google_api_key=os.getenv("GEMINI_API_KEY")
    )
    vector_store = Chroma(
        collection_name="parent_child_chunks",
        persist_directory=persist_directory,
        embedding_function=embeddings
    )
    return vector_store


def create_retriever(vector_store, store_directory="parent_docs_store"):
    parent_splitter = RecursiveCharacterTextSplitter(chunk_size=2000, chunk_overlap=200)
    child_splitter = RecursiveCharacterTextSplitter(chunk_size=300, chunk_overlap=50)

    fs = LocalFileStore(store_directory)
    store = create_kv_docstore(fs)

    retriever = ParentDocumentRetriever(
        vectorstore=vector_store,
        docstore=store,
        child_splitter=child_splitter,
        parent_splitter=parent_splitter,
    )
    return retriever


def add_documents_to_retriever(retriever, documents, batch_size=10, delay=0, max_retries=5):
    # delay=0: không nghỉ cố định giữa các lô. Khi chạm quota (429) vòng retry bên dưới
    # tự chờ 30s, 60s... rồi thử lại. Lô lỗi chưa được ghi vào vector store nên thử lại an toàn.
    total = len(documents)
    for i in range(0, total, batch_size):
        batch = documents[i:i + batch_size]

        retry_count = 0
        while retry_count < max_retries:
            try:
                retriever.add_documents(batch)
                print(f"Đã xử lý {min(i + batch_size, total)}/{total} trang")
                break
            except Exception as e:
                if "RESOURCE_EXHAUSTED" in str(e) or "429" in str(e):
                    retry_count += 1
                    wait_time = 30 * retry_count
                    print(f"Vượt quota, đợi {wait_time}s rồi thử lại (lần {retry_count}/{max_retries})...")
                    time.sleep(wait_time)
                else:
                    raise

        if retry_count >= max_retries:
            raise Exception(f"Không thể xử lý batch sau {max_retries} lần thử, vượt quota liên tục.")

        if i + batch_size < total:
            time.sleep(delay)