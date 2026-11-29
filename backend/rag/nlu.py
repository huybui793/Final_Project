"""Hiểu câu hỏi lịch sử tiếng Việt mà KHÔNG cần gọi LLM.

Ba việc chính:
    1. fold()          : bỏ dấu + hạ chữ thường để so khớp cả câu gõ không dấu.
    2. extract_time()  : tìm năm, khoảng năm, thế kỷ, thập niên trong câu hỏi.
    3. find_aliases()  : nhận ra tên gọi khác của cùng một nhân vật / sự kiện
                         ("Quang Trung" = "Nguyễn Huệ") để mở rộng câu truy vấn.

Điểm vào: analyze_query(câu hỏi) -> QueryAnalysis.
"""
import re
import unicodedata
from dataclasses import dataclass, field

YEAR_MIN, YEAR_MAX = 1, 2100


# ============================================================
# CHUẨN HÓA CHUỖI
# ============================================================

def strip_marks(text):
    """Hạ chữ thường, bỏ dấu tiếng Việt (đ -> d), GIỮ NGUYÊN dấu câu và chữ số."""
    t = unicodedata.normalize("NFD", str(text).lower().replace("đ", "d"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def fold(text):
    """Như strip_marks nhưng mọi ký tự không phải chữ/số thành một khoảng trắng."""
    return re.sub(r"[^a-z0-9]+", " ", strip_marks(text)).strip()


# ============================================================
# NHẬN DIỆN NĂM
# ============================================================

_BC = r"(?:tcn|truoc cong nguyen|truoc cn|tr\.? ?cn|bce|bc)"
_RANGE_SEP = r"(?:den|toi|-|–|—|→)"
_ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50}


def _roman(text):
    total, prev = 0, 0
    for ch in reversed(text):
        v = _ROMAN[ch]
        total += v if v >= prev else -v
        prev = max(prev, v)
    return total


def _ok(year):
    return YEAR_MIN <= year <= YEAR_MAX


@dataclass
class TimeHint:
    years: list = field(default_factory=list)      # năm đơn lẻ
    ranges: list = field(default_factory=list)     # [(từ, đến)] gồm cả thế kỷ, thập niên
    durations: list = field(default_factory=list)  # "1000 năm", "150 năm": KHÔNG phải năm

    def __bool__(self):
        return bool(self.years or self.ranges)

    def bounds(self):
        """(năm nhỏ nhất, năm lớn nhất) mà câu hỏi nhắc tới, hoặc None."""
        values = list(self.years) + [v for r in self.ranges for v in r]
        return (min(values), max(values)) if values else None

    def as_dict(self):
        out = {}
        if self.years:
            out["years"] = list(self.years)
        if self.ranges:
            out["ranges"] = [list(r) for r in self.ranges]
        return out


def extract_time(text):
    """
    Tách năm / khoảng năm / thế kỷ / thập niên khỏi câu hỏi.

    Có chủ ý bỏ qua số chỉ độ dài ("1000 năm Thăng Long", "hơn 150 năm"), ngày tháng
    (chỉ lấy phần năm) và số đi kèm đơn vị ("300 quân", "15 bộ").
    """
    w = strip_marks(text)
    hint = TimeHint()

    def consume(pattern, handler):
        nonlocal w

        def repl(m):
            handler(m)
            return " " * len(m.group(0))

        w = re.sub(pattern, repl, w)

    # 0. Ngày tháng đầy đủ: "2/9/1945", "30-4-1975" -> chỉ lấy phần năm
    def full_date(m):
        if _ok(int(m.group(1))):
            hint.years.append(int(m.group(1)))

    consume(r"(?<![\d/.-])\d{1,2}[/.-]\d{1,2}[/.-](\d{4})(?![\d/])", full_date)

    # 1. Thế kỷ: "thế kỷ XIII", "thế kỷ 13", "thế kỷ III TCN"
    def century(m):
        n = _roman(m.group("r")) if m.group("r") else int(m.group("n"))
        if not 1 <= n <= 30:
            return
        if m.group("bc"):
            hint.ranges.append((-100 * n, -(100 * (n - 1) + 1)))
        elif n <= 21:
            hint.ranges.append((100 * (n - 1) + 1, 100 * n))

    consume(
        rf"\bthe ky\s+(?:(?P<r>[ivxl]{{1,6}})\b|(?P<n>\d{{1,2}})\b)(?:\s*(?P<bc>{_BC})\b)?",
        century,
    )

    # 2. Thập niên: "những năm 1930" -> 1930-1939
    def decade(m):
        v = int(m.group(1))
        if not _ok(v):
            return
        if v % 10 == 0:
            hint.ranges.append((v, v + 9))
        else:
            hint.years.append(v)

    consume(r"\b(?:nhung nam|thap nien|thap ky)\s+(\d{4})s?\b", decade)

    # 3. TCN: khoảng "700 - 258 TCN" rồi năm đơn "179 TCN"
    def bc_range(m):
        a, b = int(m.group(1)), int(m.group(2))
        hint.ranges.append((-max(a, b), -min(a, b)))

    consume(rf"(\d{{1,4}})\s*{_RANGE_SEP}\s*(\d{{1,4}})\s*{_BC}\b", bc_range)
    consume(rf"(?<![\d/.])(\d{{1,4}})\s*{_BC}\b", lambda m: hint.years.append(-int(m.group(1))))

    # 4. Độ dài: "1000 năm Thăng Long". Không tính "1288 năm nào?" (= hỏi năm nào).
    consume(
        r"(?<![\d/.-])(?<!nam )(\d{1,4})\s*nam\b(?!\s*(?:nao|gi|thu))",
        lambda m: hint.durations.append(int(m.group(1))),
    )

    # 5. Khoảng năm: "từ 1945 đến 1975", "1858-1884", "từ năm 40 đến năm 43"
    def span(m):
        a, b = int(m.group("a")), int(m.group("b"))
        has_prefix = bool((m.group("pre") or "").strip())
        if not (_ok(a) and _ok(b)):
            return
        if not has_prefix and (a < 100 or b < 100):
            return  # "10-20 quân": cần "từ"/"năm" đứng trước mới coi là năm
        hint.ranges.append((min(a, b), max(a, b)))

    consume(
        rf"(?<![\d/.-])(?P<pre>(?:tu\s+)?(?:nam\s+)?)(?P<a>\d{{2,4}})\s*{_RANGE_SEP}\s*(?:nam\s+)?(?P<b>\d{{2,4}})(?![\d/.-])",
        span,
    )

    # 6. "năm 1945", "năm 40"
    def prefixed(m):
        if _ok(int(m.group(1))):
            hint.years.append(int(m.group(1)))

    consume(r"\bnam\s+(\d{1,4})\b(?![/]\d)", prefixed)

    # 7. Số trần 3-4 chữ số, trừ khi đi kèm đơn vị
    def bare(m):
        v = int(m.group(1))
        if 100 <= v <= YEAR_MAX:
            hint.years.append(v)

    consume(
        r"(?<![\d/.,-])(\d{3,4})(?!\d|[/.,-]\d)(?!\s*(?:km|m\b|kg|%|nguoi|quan|ban|bo|lan|vnd|usd|dong|binh|thuyen|tau))",
        bare,
    )

    hint.years = sorted(set(hint.years))
    hint.ranges = sorted(set(hint.ranges))
    return hint


# ============================================================
# ALIAS: tên gọi khác của nhân vật, triều đại, sự kiện
# ============================================================
# Phần tử đầu là tên chuẩn. Chỉ ghi những tên gọi chỉ cùng một đối tượng.

_GROUPS = [
    # --- Nhân vật ---
    ("Nguyễn Huệ", "Quang Trung", "Nguyễn Văn Huệ", "Hoàng đế Quang Trung"),
    ("Trần Hưng Đạo", "Trần Quốc Tuấn", "Hưng Đạo Vương", "Hưng Đạo Đại Vương"),
    ("Hồ Chí Minh", "Nguyễn Ái Quốc", "Nguyễn Tất Thành", "Nguyễn Sinh Cung", "Bác Hồ", "Chủ tịch Hồ Chí Minh"),
    ("Lê Lợi", "Lê Thái Tổ", "Bình Định Vương"),
    ("Lý Công Uẩn", "Lý Thái Tổ"),
    ("Đinh Bộ Lĩnh", "Đinh Tiên Hoàng", "Vạn Thắng Vương"),
    ("Lê Hoàn", "Lê Đại Hành"),
    ("Hai Bà Trưng", "Trưng Trắc", "Trưng Nhị", "Trưng Vương"),
    ("Bà Triệu", "Triệu Thị Trinh", "Triệu Trinh Nương", "Triệu Ẩu"),
    ("Mai Thúc Loan", "Mai Hắc Đế"),
    ("Phùng Hưng", "Bố Cái Đại Vương"),
    ("Lý Bí", "Lý Nam Đế", "Lý Bôn"),
    ("Ngô Quyền", "Tiền Ngô Vương"),
    ("Trần Cảnh", "Trần Thái Tông"),
    ("Trần Nhân Tông", "Điều Ngự Giác Hoàng"),
    ("Lê Thánh Tông", "Lê Tư Thành"),
    ("Nguyễn Ánh", "Gia Long", "Nguyễn Phúc Ánh"),
    ("Minh Mạng", "Nguyễn Phúc Đảm"),
    ("Bảo Đại", "Nguyễn Phúc Vĩnh Thụy"),
    ("An Dương Vương", "Thục Phán"),
    ("Triệu Đà", "Triệu Vũ Vương", "Triệu Vũ Đế"),
    ("Nguyễn Trãi", "Ức Trai"),
    ("Phan Bội Châu", "Sào Nam"),
    ("Hùng Vương", "Vua Hùng"),
    # --- Sự kiện, địa danh ---
    ("Điện Biên Phủ", "Chiến thắng Điện Biên Phủ", "Chiến dịch Điện Biên Phủ", "ĐBP"),
    ("Cách mạng tháng Tám", "Cách mạng tháng 8", "CMT8", "Tổng khởi nghĩa tháng Tám"),
    ("Hiệp định Genève", "Hiệp định Giơ-ne-vơ", "Hiệp định Geneva", "Hiệp định Giơnevơ"),
    ("Hiệp định Paris", "Hiệp định Pa-ri", "Hiệp định Pari"),
    ("Công cuộc Đổi Mới", "Đổi Mới"),
    ("Bạch Đằng", "Trận Bạch Đằng", "Sông Bạch Đằng"),
    ("Ngọc Hồi – Đống Đa", "Đống Đa", "Ngọc Hồi", "Trận Đống Đa"),
    ("Thăng Long", "Đại La", "Đông Đô", "Đông Kinh"),
    ("Văn Lang", "Hồng Bàng", "Thời Hồng Bàng"),
    ("Khởi nghĩa Lam Sơn", "Lam Sơn"),
    ("Kháng chiến chống Mỹ", "Chiến tranh chống Mỹ", "Kháng chiến chống Mỹ cứu nước", "Chiến tranh Việt Nam"),
    ("Kháng chiến chống Pháp", "Chiến tranh Đông Dương", "Chiến tranh Đông Dương lần thứ nhất"),
    ("Tết Mậu Thân", "Tổng tiến công Tết Mậu Thân"),
    ("Đại thắng mùa Xuân", "Chiến dịch Hồ Chí Minh", "Giải phóng miền Nam", "30 tháng 4"),
    ("Hòa ước Patenôtre", "Hiệp ước Patenôtre", "Hiệp ước Giáp Thân", "Hòa ước Giáp Thân"),
    ("Hòa ước Quý Mùi", "Hiệp ước Quý Mùi", "Hiệp ước Harmand"),
    ("Phong trào Cần Vương", "Chiếu Cần Vương"),
    ("Tuyên ngôn Độc lập", "Tuyên ngôn độc lập 1945", "Ngày 2 tháng 9"),
]

# Triều đại: sinh tự động các cách gọi "Nhà X / Triều X / Thời X / X triều".
_DYNASTIES = ["Ngô", "Đinh", "Tiền Lê", "Lý", "Trần", "Hồ", "Lê sơ", "Mạc", "Tây Sơn", "Nguyễn", "Hậu Lê"]


def _dynasty_group(name):
    forms = [f"Nhà {name}", f"Triều {name}", f"Thời {name}", f"Vương triều {name}"]
    if name in ("Ngô", "Đinh", "Lý", "Trần", "Hồ", "Mạc", "Nguyễn"):
        forms.append(f"{name} triều")
    return tuple(forms)


_GROUPS += [_dynasty_group(n) for n in _DYNASTIES]

# Viết tắt: chỉ dùng để mở rộng câu hỏi, không phải alias của một đối tượng.
ABBREVIATIONS = {"vn": "Việt Nam", "tcn": "trước Công nguyên"}


@dataclass(frozen=True)
class AliasGroup:
    idx: int
    names: tuple

    @property
    def canonical(self):
        return self.names[0]


def _phrase(folded):
    return re.compile(r"(?<![a-z0-9])" + re.escape(folded) + r"(?![a-z0-9])")


ALIAS_GROUPS = [AliasGroup(i, names) for i, names in enumerate(_GROUPS)]
_GROUP_PATTERNS = {g.idx: [_phrase(fold(n)) for n in g.names] for g in ALIAS_GROUPS}
# (tên đã bỏ dấu, nhóm), tên dài xếp trước: "nhà lê sơ" được thử trước "nhà lê".
_NAME_INDEX = sorted(
    ((fold(n), g.idx) for g in ALIAS_GROUPS for n in g.names),
    key=lambda item: -len(item[0]),
)
_NAME_PATTERNS = [(_phrase(fn), gi) for fn, gi in _NAME_INDEX]


def find_aliases(query):
    """Các nhóm alias xuất hiện trong câu hỏi, theo thứ tự xuất hiện. Hiểu cả câu không dấu."""
    working = fold(query)
    found = {}
    for pattern, gi in _NAME_PATTERNS:
        if gi in found:
            continue
        m = pattern.search(working)
        if m:
            found[gi] = m.start()
            # Che đoạn đã khớp để tên ngắn hơn ("Hồ Chí Minh") không khớp lần nữa
            # bên trong tên dài ("Chiến dịch Hồ Chí Minh").
            working = working[: m.start()] + " " * (m.end() - m.start()) + working[m.end():]
    return [ALIAS_GROUPS[gi] for gi, _ in sorted(found.items(), key=lambda kv: kv[1])]


def alias_hits_in_text(groups, text):
    """Số nhóm alias có ít nhất một tên gọi xuất hiện trong văn bản."""
    if not groups or not text:
        return 0
    folded = fold(text)
    return sum(any(p.search(folded) for p in _GROUP_PATTERNS[g.idx]) for g in groups)


def alias_note(groups, max_groups=3, max_names=4):
    """Câu ghi chú cho prompt. Chuỗi rỗng nếu không có alias."""
    parts = [" = ".join(g.names[:max_names]) for g in groups[:max_groups]]
    if not parts:
        return ""
    return "Các cách gọi sau trong tài liệu có thể chỉ cùng một nhân vật/sự kiện: " + "; ".join(parts) + "."


def expand_query(query, groups=None, max_groups=3, max_extra=6):
    """
    Thêm tên gọi khác vào cuối câu hỏi để truy xuất tìm được tài liệu dùng tên khác.
    Tên có dấu luôn được thêm nếu người dùng gõ không dấu.
    """
    groups = find_aliases(query) if groups is None else groups
    lowered = str(query).lower()
    extras = []
    for g in groups[:max_groups]:
        for name in g.names:
            if name.lower() not in lowered and name not in extras:
                extras.append(name)
    extras = extras[:max_extra]

    tokens = set(fold(query).split())
    extras += [full for short, full in ABBREVIATIONS.items() if short in tokens and full.lower() not in lowered]
    return f"{query} {' '.join(extras)}".strip() if extras else str(query)


# ============================================================
# ĐIỂM VÀO
# ============================================================

@dataclass
class QueryAnalysis:
    original: str
    expanded: str
    time_hint: TimeHint
    groups: list


def analyze_query(query):
    query = str(query)
    groups = find_aliases(query)
    return QueryAnalysis(
        original=query,
        expanded=expand_query(query, groups),
        time_hint=extract_time(query),
        groups=groups,
    )
