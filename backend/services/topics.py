"""Xếp câu hỏi vào một giai đoạn lịch sử ("chủ đề") để phân tích học sinh yếu ở đâu.

Danh sách giai đoạn cố định (TOPICS) để thống kê của mọi bài kiểm tra so sánh được với nhau.
Khi LLM soạn đề, nó được yêu cầu chọn một chủ đề trong danh sách này; câu do giáo viên
tự soạn (hoặc LLM chọn sai) thì guess_topic() đoán, không cần gọi LLM:

    1. Tìm từ khóa đặc trưng (tên sự kiện, nhân vật, triều đại) trong câu hỏi + đáp án đúng.
    2. Không có thì lấy năm trong câu hỏi / đáp án đúng ("năm 938", "1954") và tra khoảng năm.
    3. Vẫn không có thì xếp vào GENERAL_TOPIC.
"""
from typing import Optional

from backend.rag.nlu import extract_time, fold

GENERAL_TOPIC = "Lịch sử chung"
WORLD_TOPIC = "Lịch sử thế giới"

# (tên chủ đề, năm bắt đầu, năm kết thúc, từ khóa). Năm âm = trước Công nguyên.
# Chỉ ghi từ khóa gắn với MỘT giai đoạn ("Bạch Đằng" có cả năm 938 và 1288 nên không ghi).
_PERIODS: list[tuple[str, int, int, tuple[str, ...]]] = [
    ("Văn Lang – Âu Lạc", -3000, -180,
     ("hong bang", "van lang", "au lac", "hung vuong", "vua hung", "an duong vuong", "thuc phan", "co loa")),
    ("Bắc thuộc", -179, 938,
     ("bac thuoc", "hai ba trung", "trung trac", "trung nhi", "ba trieu", "trieu thi trinh", "ly bi",
      "ly nam de", "van xuan", "mai thuc loan", "phung hung", "khuc thua du", "duong dinh nghe", "trieu da")),
    ("Ngô – Đinh – Tiền Lê", 939, 1008,
     ("ngo quyen", "nha ngo", "dinh bo linh", "dinh tien hoang", "nha dinh", "dai co viet", "hoa lu",
      "le hoan", "le dai hanh", "tien le")),
    ("Nhà Lý", 1009, 1225,
     ("nha ly", "ly cong uan", "ly thai to", "ly thuong kiet", "chieu doi do", "nhu nguyet", "ly thanh tong")),
    ("Nhà Trần", 1226, 1399,
     ("nha tran", "tran hung dao", "tran quoc tuan", "nguyen mong", "mong nguyen", "quan nguyen",
      "tran nhan tong", "hich tuong si", "tran thai tong", "dien hong")),
    ("Nhà Hồ – Thuộc Minh", 1400, 1427, ("nha ho", "ho quy ly", "thuoc minh", "giac minh")),
    ("Nhà Lê – Mạc – Trịnh Nguyễn", 1428, 1770,
     ("le loi", "lam son", "nguyen trai", "binh ngo dai cao", "le thanh tong", "le so", "nha mac",
      "trinh nguyen", "hau le", "chua trinh", "chua nguyen")),
    ("Tây Sơn", 1771, 1801, ("tay son", "nguyen hue", "quang trung", "dong da", "ngoc hoi", "rach gam")),
    ("Nhà Nguyễn – Pháp thuộc", 1802, 1929,
     ("nha nguyen", "gia long", "minh mang", "can vuong", "phan boi chau", "phan chau trinh", "dong du",
      "duy tan", "patenotre", "harmand", "quy mui", "giap than", "khai thac thuoc dia")),
    ("Đảng ra đời – Cách mạng tháng Tám", 1930, 1945,
     ("dang cong san viet nam ra doi", "thanh lap dang", "xo viet nghe tinh", "cach mang thang tam",
      "cach mang thang 8", "tong khoi nghia", "mat tran viet minh", "tuyen ngon doc lap", "luan cuong chinh tri")),
    ("Kháng chiến chống Pháp", 1946, 1954,
     ("chong phap", "toan quoc khang chien", "viet bac", "bien gioi thu dong", "dien bien phu", "geneve",
      "gio ne vo", "geneva")),
    ("Kháng chiến chống Mỹ", 1955, 1975,
     ("chong my", "dong khoi", "mau than", "hiep dinh paris", "hiep dinh pa ri", "chien tranh dac biet",
      "chien tranh cuc bo", "viet nam hoa", "chien dich ho chi minh", "giai phong mien nam", "30 thang 4")),
    ("Việt Nam từ 1976 đến nay", 1976, 2100,
     ("doi moi", "dai hoi vi", "thong nhat dat nuoc", "cong nghiep hoa", "hoi nhap quoc te", "asean", "wto")),
]
_WORLD_KEYWORDS = ("the gioi thu", "chien tranh lanh", "lien xo", "cach mang phap", "cach mang thang muoi",
                   "phuc hung", "hy lap co dai", "la ma co dai", "dong au")

TOPICS: list[str] = [name for name, *_ in _PERIODS] + [WORLD_TOPIC, GENERAL_TOPIC]


def _contains(folded: str, keyword: str) -> bool:
    return f" {keyword} " in f" {folded} "


def topic_for_year(year: int) -> Optional[str]:
    for name, start, end, _ in _PERIODS:
        if start <= year <= end:
            return name
    return None


def guess_topic(question: str, correct_option: str = "") -> str:
    """Giai đoạn lịch sử của một câu hỏi trắc nghiệm."""
    text = f"{question} {correct_option}"
    folded = fold(text)

    for name, _start, _end, keywords in _PERIODS:
        if any(_contains(folded, k) for k in keywords):
            return name
    if any(_contains(folded, k) for k in _WORLD_KEYWORDS):
        return WORLD_TOPIC

    bounds = extract_time(text).bounds()
    if bounds:
        middle = (bounds[0] + bounds[1]) // 2
        return topic_for_year(middle) or GENERAL_TOPIC
    return GENERAL_TOPIC


def normalize_topic(topic: object, question: str, correct_option: str = "") -> str:
    """Chủ đề hợp lệ: giữ nếu nằm trong TOPICS, ngược lại đoán lại.

    Bài cũ lưu topic = "Lịch sử" cho mọi câu, nên cũng được đoán lại ở đây.
    """
    text = str(topic or "").strip()
    return text if text in TOPICS and text != GENERAL_TOPIC else guess_topic(question, correct_option)
