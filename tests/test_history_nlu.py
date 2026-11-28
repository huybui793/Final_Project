import sys
import types
import unittest

# rag_pipeline import các thư viện nặng; thay bằng bản giả để test chạy được ở bất kỳ máy nào.
for name in ("dotenv", "langchain_google_genai", "core.ytb_process"):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["dotenv"].load_dotenv = getattr(sys.modules["dotenv"], "load_dotenv", lambda *a, **k: None)
sys.modules["langchain_google_genai"].ChatGoogleGenerativeAI = getattr(
    sys.modules["langchain_google_genai"], "ChatGoogleGenerativeAI", object
)
sys.modules["core.ytb_process"].search_youtube_videos = getattr(
    sys.modules["core.ytb_process"], "search_youtube_videos", lambda q: []
)

from core.rag_pipeline import _format_sources, _page_ranges  # noqa: E402


class SourceTests(unittest.TestCase):
    def test_same_file_pages_are_merged(self):
        metas = [{"source": "D:/x/9. Doan Thi Hue_92-99.pdf", "page": p} for p in (6, 0, 2)]
        self.assertEqual(_format_sources(metas), ["9. Doan Thi Hue_92-99.pdf (trang 1, 3, 7)"])

    def test_consecutive_pages_become_a_range(self):
        self.assertEqual(_page_ranges([4, 2, 3, 9, 1]), "1–4, 9")
        self.assertEqual(_page_ranges([5]), "5")

    def test_multiple_files_keep_first_seen_order(self):
        metas = [
            {"source": "b.pdf", "page": 1},
            {"source": "a.pdf", "page": 0},
            {"source": "b.pdf", "page": 2},
        ]
        self.assertEqual(_format_sources(metas), ["b.pdf (trang 2–3)", "a.pdf (trang 1)"])

    def test_windows_path_and_missing_page(self):
        self.assertEqual(_format_sources([{"source": "C:\\docs\\su.pdf"}]), ["su.pdf"])

    def test_no_source(self):
        self.assertEqual(_format_sources([{}, {"page": 3}]), [])


if __name__ == "__main__":
    unittest.main()
