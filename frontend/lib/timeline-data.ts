// Dữ liệu dòng thời gian (biên soạn học tập). Năm âm = TCN. end = năm kết thúc nếu là một giai đoạn.
export type Cat = { id: string; label: string; color: string }
export type TLEvent = { id: string; year: number; end: number | null; title: string; cat: string; featured: boolean; summary: string; note?: string; period: string }

export const CATS: Cat[] = [
  // Bảng màu dịu, hợp với tông nâu - hồng đất - kem của giao diện (không dùng màu bão hòa).
  { id: 'dyn', label: 'Triều đại', color: '#c9a06a' },
  { id: 'war', label: 'Chiến tranh', color: '#b4584f' },
  { id: 'pol', label: 'Chính trị', color: '#7c9885' },
  { id: 'cul', label: 'Văn hóa & khảo cổ', color: '#a07a94' },
  { id: 'eco', label: 'Kinh tế & xã hội', color: '#8d857a' },
  { id: 'dip', label: 'Ngoại giao', color: '#6f8ba3' },
]

export const PERIODS = [
  { id: 'co-dai', title: 'Cổ đại', range: 'Trước năm 40', from: -9999, to: 39, keys: ['hồng bàng – văn lang'] },
  { id: 'bac-thuoc', title: 'Bắc thuộc & tự chủ', range: '40 – 938', from: 40, to: 938, keys: ['bắc thuộc'] },
  { id: 'dai-viet', title: 'Đại Việt độc lập', range: '939 – 1406', from: 939, to: 1406, keys: ['nhà lý', 'nhà trần', 'nhà đinh'] },
  { id: 'minh', title: 'Thuộc Minh & Lam Sơn', range: '1407 – 1427', from: 1407, to: 1427, keys: ['thời thuộc minh'] },
  { id: 'le-so', title: 'Lê sơ', range: '1428 – 1526', from: 1428, to: 1526, keys: ['nhà lê'] },
  { id: 'chia-cat', title: 'Chia cắt & mở cõi', range: '1527 – 1801', from: 1527, to: 1801, keys: [] },
  { id: 'nguyen', title: 'Triều Nguyễn', range: '1802 – 1857', from: 1802, to: 1857, keys: ['nhà nguyễn'] },
  { id: 'thuoc-dia', title: 'Thuộc địa & chuyển giao', range: '1858 – 1944', from: 1858, to: 1944, keys: [] },
  { id: 'hien-dai', title: 'Việt Nam hiện đại', range: '1945 – 1975', from: 1945, to: 1975, keys: [] },
  { id: 'duong-dai', title: 'Việt Nam đương đại', range: '1976 – nay', from: 1976, to: 9999, keys: [] },
]

const RAW: [number, number | null, string, string, 0 | 1, string, string?][] = [
  [-2000, -1500, 'Văn hóa Phùng Nguyên', 'cul', 0, 'Các di chỉ ở lưu vực sông Hồng giữ lại công cụ đá, đồ gốm và đồ trang sức của cư dân Việt cổ.', 'Niên đại khảo cổ học, mang tính ước chừng.'],
  [-1500, -1000, 'Văn hóa Đồng Đậu', 'cul', 0, 'Cư dân sống trên các gò đồi trung du Bắc Bộ, trồng lúa và bắt đầu luyện đồng.', 'Niên đại khảo cổ học, mang tính ước chừng.'],
  [-1000, -700, 'Văn hóa Gò Mun', 'cul', 0, 'Kỹ thuật đúc đồng phát triển hơn, tạo nền cho văn hóa Đông Sơn.', 'Niên đại khảo cổ học, mang tính ước chừng.'],
  [-700, 100, 'Văn hóa Đông Sơn', 'cul', 1, 'Nền văn hóa đồng thau nổi bật ở lưu vực sông Hồng, sông Mã, sông Cả; để lại trống đồng và dấu tích nông nghiệp lúa nước.', 'Niên đại khảo cổ học, mang tính ước chừng.'],
  [-700, -258, 'Nhà nước Văn Lang', 'dyn', 1, 'Theo truyền thuyết và cách phân kỳ phổ biến, các vua Hùng lập nước Văn Lang ở vùng trung du và châu thổ sông Hồng.', 'Mốc thời gian dựa trên truyền thuyết và khảo cổ học.'],
  [-257, -179, 'Nhà nước Âu Lạc', 'dyn', 1, 'An Dương Vương hợp nhất người Âu Việt và Lạc Việt, đóng đô ở Cổ Loa.'],
  [-179, null, 'Triệu Đà sáp nhập Âu Lạc', 'pol', 0, 'Triệu Đà đưa Âu Lạc vào Nam Việt, mở đầu thời kỳ bị phương Bắc cai trị.'],
  [-111, null, 'Nhà Hán đặt quận huyện', 'pol', 0, 'Sau khi chiếm Nam Việt, nhà Hán lập các quận và cai trị trực tiếp vùng đất này.'],
  [40, 43, 'Khởi nghĩa Hai Bà Trưng', 'war', 1, 'Trưng Trắc và Trưng Nhị dấy binh từ Mê Linh, giành quyền tự chủ trước khi bị quân Hán đàn áp.'],
  [248, null, 'Khởi nghĩa Bà Triệu', 'war', 0, 'Triệu Thị Trinh lãnh đạo cuộc khởi nghĩa chống chính quyền Đông Ngô.'],
  [544, 602, 'Nhà nước Vạn Xuân', 'dyn', 0, 'Lý Bí xưng đế, đặt quốc hiệu Vạn Xuân sau cuộc khởi nghĩa năm 542.'],
  [722, null, 'Khởi nghĩa Mai Thúc Loan', 'war', 0, 'Mai Thúc Loan nổi dậy ở Hoan Châu, xưng Mai Hắc Đế, chống chính quyền nhà Đường.'],
  [905, null, 'Khúc Thừa Dụ giành quyền tự chủ', 'pol', 1, 'Khúc Thừa Dụ nắm quyền tiết độ sứ, mở đầu giai đoạn tự chủ trước khi giành độc lập hoàn toàn.'],
  [938, null, 'Chiến thắng Bạch Đằng', 'war', 1, 'Ngô Quyền đánh bại quân Nam Hán trên sông Bạch Đằng, chấm dứt thời kỳ Bắc thuộc.'],
  [939, null, 'Ngô Quyền xưng vương', 'dyn', 0, 'Ngô Quyền xưng vương, đóng đô ở Cổ Loa, đặt nền móng cho quốc gia độc lập.'],
  [968, null, 'Đinh Bộ Lĩnh lập nước Đại Cồ Việt', 'dyn', 1, 'Sau khi dẹp loạn mười hai sứ quân, Đinh Bộ Lĩnh lên ngôi hoàng đế, đóng đô ở Hoa Lư.'],
  [1010, null, 'Thăng Long được định đô', 'pol', 1, 'Lý Thái Tổ dời đô từ Hoa Lư ra Đại La và đổi tên thành Thăng Long.'],
  [1070, null, 'Dựng Văn Miếu', 'cul', 0, 'Văn Miếu được xây ở Thăng Long dưới triều Lý Thánh Tông.'],
  [1075, null, 'Khoa thi Nho học đầu tiên', 'eco', 0, 'Triều đình tổ chức khoa thi tuyển chọn người có học vào bộ máy nhà nước.'],
  [1076, null, 'Chiến thắng sông Như Nguyệt', 'war', 0, 'Lý Thường Kiệt chỉ huy quân dân Đại Việt chặn đứng cuộc tiến công của quân Tống.'],
  [1225, null, 'Nhà Trần được thành lập', 'dyn', 1, 'Trần Cảnh lên ngôi, mở đầu vương triều Trần.'],
  [1258, 1288, 'Ba lần kháng chiến chống Nguyên – Mông', 'war', 1, 'Vào các năm 1258, 1285 và 1287–1288, quân dân Đại Việt dưới triều Trần đánh bại các cuộc xâm lược.'],
  [1288, null, 'Bạch Đằng mùa xuân 1288', 'war', 0, 'Trần Hưng Đạo chỉ huy trận quyết chiến trên sông Bạch Đằng.'],
  [1400, null, 'Hồ Quý Ly lập nhà Hồ', 'dyn', 0, 'Hồ Quý Ly truất ngôi nhà Trần, lập triều Hồ và thực hiện nhiều cải cách.'],
  [1407, 1427, 'Thời thuộc Minh', 'pol', 0, 'Nhà Minh chiếm Đại Ngu sau thất bại của nhà Hồ và đặt ách đô hộ trong hai thập kỷ.'],
  [1418, 1427, 'Khởi nghĩa Lam Sơn', 'war', 1, 'Lê Lợi dựng cờ khởi nghĩa ở Lam Sơn, Thanh Hóa; sau mười năm kháng chiến, nghĩa quân giành thắng lợi.'],
  [1428, null, 'Lê Lợi lên ngôi, mở đầu nhà Lê', 'dyn', 1, 'Lê Lợi lên ngôi hoàng đế, khôi phục quốc hiệu Đại Việt; Nguyễn Trãi soạn Bình Ngô đại cáo.'],
  [1471, null, 'Lê Thánh Tông chinh phạt Chiêm Thành', 'war', 0, 'Cuộc tiến quân năm 1471 mở rộng lãnh thổ Đại Việt về phía nam.'],
  [1484, null, 'Dựng bia tiến sĩ', 'cul', 0, 'Lê Thánh Tông cho dựng bia ghi danh người đỗ đại khoa tại Văn Miếu.'],
  [1527, null, 'Mạc Đăng Dung lập nhà Mạc', 'dyn', 0, 'Mạc Đăng Dung cướp ngôi nhà Lê sơ, mở ra thời kỳ Nam – Bắc triều.'],
  [1558, null, 'Nguyễn Hoàng vào Thuận Hóa', 'pol', 0, 'Nguyễn Hoàng trấn thủ Thuận Hóa, đặt cơ sở cho xứ Đàng Trong.'],
  [1698, null, 'Nguyễn Hữu Cảnh lập phủ Gia Định', 'pol', 0, 'Chúa Nguyễn đặt phủ Gia Định, củng cố việc quản lý vùng đất Nam Bộ.'],
  [1771, 1802, 'Phong trào Tây Sơn', 'war', 1, 'Anh em Nguyễn Nhạc, Nguyễn Huệ, Nguyễn Lữ khởi nghĩa ở Tây Sơn và từng bước thống nhất đất nước.'],
  [1785, null, 'Chiến thắng Rạch Gầm – Xoài Mút', 'war', 0, 'Nguyễn Huệ đánh tan quân Xiêm xâm lược trên sông Tiền.'],
  [1789, null, 'Chiến thắng Ngọc Hồi – Đống Đa', 'war', 1, 'Vua Quang Trung đại phá quân Thanh vào mùa xuân năm Kỷ Dậu.'],
  [1802, null, 'Nguyễn Ánh lên ngôi, lập triều Nguyễn', 'dyn', 1, 'Nguyễn Ánh lên ngôi, lấy niên hiệu Gia Long, đặt kinh đô ở Phú Xuân.'],
  [1831, 1832, 'Cải cách hành chính của Minh Mạng', 'pol', 0, 'Vua Minh Mạng chia cả nước thành các tỉnh và tăng cường quyền lực trung ương.'],
  [1858, null, 'Pháp tấn công Đà Nẵng', 'war', 1, 'Liên quân Pháp – Tây Ban Nha nổ súng ở Đà Nẵng, mở đầu cuộc xâm lược Việt Nam.'],
  [1884, null, 'Hiệp ước Patenôtre', 'dip', 0, 'Triều Nguyễn công nhận quyền bảo hộ của Pháp, mất quyền tự chủ về ngoại giao và nội trị.'],
  [1885, 1896, 'Phong trào Cần Vương', 'war', 0, 'Hưởng ứng chiếu Cần Vương, văn thân và sĩ phu dấy binh chống Pháp ở nhiều vùng.'],
  [1930, null, 'Đảng Cộng sản Việt Nam thành lập', 'pol', 1, 'Ngày 3 tháng 2 năm 1930, các tổ chức cộng sản hợp nhất tại Hương Cảng.'],
  [1945, null, 'Cách mạng tháng Tám và Tuyên ngôn Độc lập', 'pol', 1, 'Ngày 2 tháng 9 năm 1945, Chủ tịch Hồ Chí Minh đọc Tuyên ngôn Độc lập tại quảng trường Ba Đình.'],
  [1946, null, 'Toàn quốc kháng chiến', 'war', 0, 'Ngày 19 tháng 12 năm 1946, Chủ tịch Hồ Chí Minh kêu gọi toàn quốc kháng chiến chống Pháp.'],
  [1954, null, 'Chiến thắng Điện Biên Phủ', 'war', 1, 'Chiến dịch kết thúc thắng lợi ngày 7 tháng 5 năm 1954 sau 56 ngày đêm.'],
  [1954, null, 'Hiệp định Genève', 'dip', 0, 'Hiệp định đình chiến chia cắt tạm thời đất nước ở vĩ tuyến 17.'],
  [1968, null, 'Tổng tiến công Tết Mậu Thân', 'war', 0, 'Các cuộc tiến công đồng loạt vào nhiều đô thị miền Nam trong dịp Tết Mậu Thân.'],
  [1973, null, 'Hiệp định Paris', 'dip', 0, 'Hiệp định chấm dứt chiến tranh, lập lại hòa bình ở Việt Nam được ký ngày 27 tháng 1 năm 1973.'],
  [1975, null, 'Đại thắng mùa Xuân', 'war', 1, 'Ngày 30 tháng 4 năm 1975, miền Nam được giải phóng, đất nước thống nhất về mặt lãnh thổ.'],
  [1976, null, 'Quốc hiệu Cộng hòa Xã hội Chủ nghĩa Việt Nam', 'pol', 0, 'Quốc hội thống nhất quyết định tên nước và các thiết chế nhà nước trong cả nước.'],
  [1986, null, 'Khởi đầu công cuộc Đổi mới', 'eco', 1, 'Đại hội VI của Đảng đề ra đường lối Đổi mới, mở ra giai đoạn phát triển kinh tế mới.'],
  [1995, null, 'Bình thường hóa quan hệ với Mỹ, gia nhập ASEAN', 'dip', 1, 'Việt Nam mở rộng quan hệ đối ngoại và hội nhập khu vực.'],
  [2007, null, 'Gia nhập WTO', 'eco', 0, 'Việt Nam trở thành thành viên thứ 150 của Tổ chức Thương mại Thế giới.'],
]

export const periodOf = (y: number) => PERIODS.find(p => y >= p.from && y <= p.to) || PERIODS[0]
export const catOf = (id: string) => CATS.find(c => c.id === id) || CATS[0]
export const yearLabel = (y: number) => (y < 0 ? `${-y} TCN` : String(y))
export const dateLabel = (e: { year: number; end: number | null }) =>
  e.end == null ? yearLabel(e.year) : e.year < 0 && e.end < 0 ? `${-e.year} – ${-e.end} TCN` : `${yearLabel(e.year)} – ${yearLabel(e.end)}`

export const EVENTS: TLEvent[] = RAW
  .map(([year, end, title, cat, f, summary, note]) => ({ year, end, title, cat, featured: f === 1, summary, note, period: periodOf(year).id, id: '' }))
  .sort((a, b) => a.year - b.year || (b.end ?? b.year) - (a.end ?? a.year))
  .map((e, i) => ({ ...e, id: 't' + i }))