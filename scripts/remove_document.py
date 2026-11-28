"""Liệt kê / xóa tài liệu đã nạp (cả kho chung lẫn kho riêng) để thử lại từ đầu.

Chạy khi BACKEND ĐÃ TẮT (Windows khóa file Chroma):

    python scripts/remove_document.py --list
    python scripts/remove_document.py --name COMP1649        # xóa mọi tài liệu có tên chứa chuỗi này
    python scripts/remove_document.py --name COMP1649 --yes  # không hỏi lại
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import pdf_process as pp  # noqa: E402

CHROMA_DIR = "chroma_db"
PARENT_DIR = "parent_docs_store"


def find_entries(manifest, needle):
    needle = needle.lower()
    return {k: e for k, e in manifest.items() if needle in str(e.get("name", "")).lower()}


def remove_entries(vector_store, retriever, directory, keys):
    """Xóa các mục manifest + đoạn con trong Chroma + đoạn cha trong docstore. Trả về số mục đã xóa."""
    manifest = pp._load_manifest(directory)
    removed = 0
    for key in keys:
        entry = manifest.get(key)
        if not entry:
            continue
        fh = entry.get("file_hash") or key.split(":")[-1]
        # Tài liệu nạp trước khi có file_hash trong metadata chỉ khớp được theo tên nguồn.
        for where in ({"file_hash": fh}, {"source": entry.get("name")}):
            if where.get("file_hash") is None and where.get("source") is None:
                continue
            if "owner_id" in entry:
                where = {"$and": [{"owner_id": entry["owner_id"]}, where]}
            found = vector_store.get(where=where)
            if found["ids"]:
                vector_store.delete(ids=found["ids"])
                parents = sorted({m["doc_id"] for m in found["metadatas"] if m and m.get("doc_id")})
                if parents:
                    retriever.docstore.mdelete(parents)
                break
        del manifest[key]
        removed += 1
    if removed:
        pp._save_manifest(manifest, directory)
    return removed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--name", help="chuỗi có trong tên file")
    ap.add_argument("--yes", action="store_true")
    args = ap.parse_args()

    manifest = pp._load_manifest(CHROMA_DIR)
    if args.list or not args.name:
        for k, e in manifest.items():
            scope = f"riêng ({e['owner_id']})" if e.get("owner_id") else "chung"
            print(f"- {e.get('name')}  [{scope}]  {e.get('indexed_at', '')}")
        if not manifest:
            print("(kho trống)")
        return

    matches = find_entries(manifest, args.name)
    if not matches:
        print("Không có tài liệu nào khớp.")
        return
    for e in matches.values():
        print("Sẽ xóa:", e.get("name"), "-", "riêng" if e.get("owner_id") else "chung")
    if not args.yes and input("Xóa? (y/N) ").strip().lower() != "y":
        print("Đã hủy.")
        return

    from dotenv import load_dotenv
    load_dotenv()
    store = pp.create_vector_store(CHROMA_DIR)
    retriever = pp.create_retriever(store, PARENT_DIR)
    print("Đã xóa", remove_entries(store, retriever, CHROMA_DIR, list(matches)), "tài liệu.")


if __name__ == "__main__":
    main()
