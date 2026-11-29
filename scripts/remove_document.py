"""Liệt kê / xóa tài liệu đã nạp (cả kho chung lẫn kho riêng) để thử lại từ đầu.

Chạy khi BACKEND ĐÃ TẮT (Windows khóa file Chroma khi server đang mở):

    python scripts/remove_document.py --list
    python scripts/remove_document.py --name COMP1649        # xóa mọi tài liệu có tên chứa chuỗi này
    python scripts/remove_document.py --name COMP1649 --yes  # không hỏi lại
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.config import settings  # noqa: E402
from backend.db import documents  # noqa: E402


def describe(entry: dict) -> str:
    scope = f"riêng ({entry['owner_id']})" if entry.get("owner_id") else "chung"
    return f"{entry.get('name')}  [{scope}]  {entry.get('indexed_at', '')}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--name", help="chuỗi có trong tên file")
    parser.add_argument("--yes", action="store_true")
    args = parser.parse_args()

    documents.import_legacy_manifest(settings.chroma_dir / "indexed_files.json")
    entries = documents.list_all()
    if args.list or not args.name:
        for entry in entries:
            print("-", describe(entry))
        if not entries:
            print("(kho trống)")
        return

    needle = args.name.lower()
    matches = [e for e in entries if needle in str(e.get("name", "")).lower()]
    if not matches:
        print("Không có tài liệu nào khớp.")
        return
    for entry in matches:
        print("Sẽ xóa:", describe(entry))
    if not args.yes and input("Xóa? (y/N) ").strip().lower() != "y":
        print("Đã hủy.")
        return

    from backend.rag.store import get_knowledge_base

    kb = get_knowledge_base()
    for entry in matches:
        kb.delete_file(entry.get("owner_id"), entry["file_hash"], source_name=entry.get("name"))
        documents.remove(entry.get("owner_id"), entry["file_hash"])
    print("Đã xóa", len(matches), "tài liệu.")


if __name__ == "__main__":
    main()
