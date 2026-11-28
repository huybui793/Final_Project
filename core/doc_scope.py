"""Phạm vi tài liệu: kho chung (giáo viên) và kho riêng của từng người dùng.

- Tài liệu chung (giáo viên/quản trị tải lên, và toàn bộ tài liệu cũ) KHÔNG có
  `owner_id`/`scope` trong metadata nên mọi người đều truy xuất được.
- Tài liệu riêng của học viên mang `owner_id=<user_id>` và `scope="private"`;
  chỉ chủ sở hữu truy xuất được.

Metadata của đoạn cha được ParentDocumentRetriever sao chép sang các đoạn con,
nên bộ lọc áp dụng được ở bước tìm kiếm vector. Module này cố ý không import
thư viện nặng để cổng liên quan và test dùng được ở mọi nơi.
"""

PRIVATE_SCOPE = "private"


def visible_filter(owner_id):
    """Bộ lọc metadata của Chroma: tài liệu chung + tài liệu riêng của `owner_id`.

    owner_id=None nghĩa là không lọc (Streamlit, công cụ đánh giá chạy trên kho chung).
    `$ne` khớp cả tài liệu không có trường `scope`, nên tài liệu cũ vẫn thấy được.
    """
    if owner_id is None:
        return None
    return {"$or": [{"owner_id": str(owner_id)}, {"scope": {"$ne": PRIVATE_SCOPE}}]}


def scoped_retriever(retriever, owner_id):
    """Bản sao nhẹ của retriever (dùng chung vector store và docstore) có áp bộ lọc."""
    flt = visible_filter(owner_id)
    if flt is None:
        return retriever
    kwargs = dict(getattr(retriever, "search_kwargs", None) or {})
    kwargs["filter"] = flt
    return retriever.model_copy(update={"search_kwargs": kwargs})


def tag_documents(documents, owner_id=None, file_hash=None):
    """Gắn chủ sở hữu và mã file vào metadata trước khi nạp vào retriever."""
    for doc in documents:
        if file_hash:
            doc.metadata["file_hash"] = file_hash
        if owner_id is not None:
            doc.metadata["owner_id"] = str(owner_id)
            doc.metadata["scope"] = PRIVATE_SCOPE
    return documents
