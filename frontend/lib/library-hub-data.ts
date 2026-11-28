// Dữ liệu cho trang Thư viện: nhân vật, địa danh, câu chuyện. Biên soạn học tập; 'related' khớp theo tiêu đề mục ở timeline-data.
export const PEOPLE_GROUPS = ['Vua & triều đại', 'Tướng lĩnh & khởi nghĩa', 'Văn hóa & tư tưởng', 'Cách mạng & chính trị'] as const
export type Group = typeof PEOPLE_GROUPS[number]
export type PersonRow = [name: string, years: string, group: Group, activeYear: number, summary: string, related: string[]]
const V: Group = 'Vua & triều đại', T: Group = 'Tướng lĩnh & khởi nghĩa', C: Group = 'Văn hóa & tư tưởng', R: Group = 'Cách mạng & chính trị'

export const PEOPLE: PersonRow[] = [
  ['An Dương Vương', 'Thế kỷ III TCN', V, -257, 'Thục Phán, thủ lĩnh người Âu Việt, lập nước Âu Lạc và đóng đô ở Cổ Loa. Theo truyền thuyết, nhà nước của ông gắn với thành Cổ Loa và chiếc nỏ thần.', ['Nhà nước Âu Lạc']],
  ['Trưng Trắc và Trưng Nhị', '? – 43', T, 40, 'Hai chị em dấy binh chống chính quyền nhà Hán năm 40 và được tôn là Trưng Vương; cuộc khởi nghĩa kéo dài đến năm 43.', ['Khởi nghĩa Hai Bà Trưng', 'Hai Bà Trưng hy sinh']],
  ['Triệu Thị Trinh', '? – 248', T, 248, 'Còn gọi là Bà Triệu, lãnh đạo cuộc khởi nghĩa chống chính quyền nhà Ngô ở vùng Cửu Chân giữa thế kỷ III.', ['Khởi nghĩa Bà Triệu']],
  ['Lý Nam Đế (Lý Bí)', '503 – 548', V, 544, 'Lý Bí khởi nghĩa chống nhà Lương, xưng đế năm 544 và lập nhà nước Vạn Xuân.', ['Nhà nước Vạn Xuân']],
  ['Phùng Hưng', 'Thế kỷ VIII', T, 776, 'Thủ lĩnh cuộc khởi nghĩa chống chính quyền đô hộ nhà Đường, về sau được tôn là Bố Cái Đại Vương.', ['Khởi nghĩa Phùng Hưng']],
  ['Khúc Thừa Dụ', '? – 907', V, 905, 'Hào trưởng ở Hồng Châu, năm 905 giành quyền tự chủ, đặt nền móng cho họ Khúc.', ['Khúc Thừa Dụ giành quyền tự chủ']],
  ['Ngô Quyền', '897 – 944', T, 938, 'Đánh bại quân Nam Hán trên sông Bạch Đằng năm 938, sau đó xưng vương và đóng đô ở Cổ Loa.', ['Chiến thắng Bạch Đằng', 'Ngô Quyền xưng vương']],
  ['Đinh Bộ Lĩnh', '924 – 979', V, 968, 'Dẹp loạn mười hai sứ quân, lên ngôi hoàng đế, đặt quốc hiệu Đại Cồ Việt và đóng đô ở Hoa Lư.', ['Loạn mười hai sứ quân', 'Đinh Bộ Lĩnh lập nước Đại Cồ Việt']],
  ['Lê Hoàn', '941 – 1005', V, 981, 'Lập nhà Tiền Lê và chỉ huy cuộc kháng chiến đánh bại quân Tống năm 981.', ['Lê Hoàn xưng đế, đại phá quân Tống']],
  ['Lý Thái Tổ', '974 – 1028', V, 1010, 'Lý Công Uẩn lập nhà Lý năm 1009 và dời đô từ Hoa Lư ra Thăng Long năm 1010.', ['Lý Thái Tổ lên ngôi', 'Thăng Long được định đô']],
  ['Lý Thường Kiệt', '1019 – 1105', T, 1076, 'Danh tướng nhà Lý, chỉ huy cuộc tiến công sang đất Tống năm 1075 và phòng tuyến sông Như Nguyệt năm 1076.', ['Cuộc tiến công sang nhà Tống', 'Chiến thắng sông Như Nguyệt']],
  ['Ỷ Lan', '? – 1117', V, 1072, 'Mẹ của Lý Nhân Tông, cùng đại thần nhiếp chính khi nhà vua còn nhỏ vào năm 1072.', ['Lý Nhân Tông lên ngôi']],
  ['Trần Thái Tông', '1218 – 1277', V, 1226, 'Vị vua đầu tiên của nhà Trần; dưới thời ông, Đại Việt trải qua cuộc xâm lược Mông Cổ lần thứ nhất.', ['Trần Thái Tông lên ngôi', 'Quân Mông Cổ chiếm Thăng Long lần thứ nhất']],
  ['Trần Hưng Đạo', '1228 – 1300', T, 1285, 'Trần Quốc Tuấn, tổng chỉ huy các cuộc kháng chiến chống quân Nguyên – Mông, tác giả Hịch tướng sĩ.', ['Trần Hưng Đạo đánh bại quân Nguyên', 'Bạch Đằng mùa xuân 1288']],
  ['Trần Nhân Tông', '1258 – 1308', V, 1284, 'Vua nhà Trần lãnh đạo cuộc kháng chiến lần hai và lần ba; về sau xuất gia và được xem là người sáng lập Thiền phái Trúc Lâm.', ['Hội nghị Bình Than', 'Hội nghị Diên Hồng']],
  ['Hồ Quý Ly', '1336 – khoảng 1407', V, 1400, 'Lập nhà Hồ năm 1400, tiến hành nhiều cải cách và cho xây thành nhà Hồ.', ['Hồ Quý Ly lập nhà Hồ']],
  ['Lê Lợi', '1385 – 1433', T, 1418, 'Thủ lĩnh khởi nghĩa Lam Sơn, đánh đuổi quân Minh và lên ngôi năm 1428, mở đầu nhà Lê.', ['Khởi nghĩa Lam Sơn', 'Lê Lợi lên ngôi, mở đầu nhà Lê']],
  ['Nguyễn Trãi', '1380 – 1442', C, 1428, 'Quân sư của Lê Lợi, tác giả Bình Ngô đại cáo; đồng thời là nhà thơ, nhà tư tưởng lớn của dân tộc.', ['Khởi nghĩa Lam Sơn']],
  ['Lê Thánh Tông', '1442 – 1497', V, 1460, 'Vua thời Lê sơ, nổi tiếng với cải cách hành chính, Bộ luật Hồng Đức và việc dựng bia tiến sĩ.', ['Lê Thánh Tông lên ngôi', 'Ban hành Bộ luật Hồng Đức', 'Dựng bia tiến sĩ']],
  ['Mạc Đăng Dung', '1483 – 1541', V, 1527, 'Lập nhà Mạc năm 1527, mở đầu giai đoạn đối đầu giữa nhà Mạc và nhà Lê.', ['Mạc Đăng Dung lập nhà Mạc', 'Chiến tranh Lê – Mạc']],
  ['Nguyễn Hoàng', '1525 – 1613', V, 1558, 'Năm 1558 vào trấn thủ Thuận Hóa, đặt nền móng cho xứ Đàng Trong của các chúa Nguyễn.', ['Nguyễn Hoàng vào Thuận Hóa']],
  ['Nguyễn Huệ (Quang Trung)', '1753 – 1792', T, 1789, 'Anh hùng Tây Sơn, xưng đế năm 1788 với niên hiệu Quang Trung và đại phá quân Thanh mùa xuân 1789.', ['Nguyễn Huệ xưng đế', 'Chiến thắng Ngọc Hồi – Đống Đa', 'Chiến thắng Rạch Gầm – Xoài Mút']],
  ['Gia Long (Nguyễn Ánh)', '1762 – 1820', V, 1802, 'Nguyễn Ánh đánh bại Tây Sơn, lên ngôi năm 1802, lập triều Nguyễn và đóng đô ở Phú Xuân.', ['Nguyễn Ánh lên ngôi, lập triều Nguyễn']],
  ['Nguyễn Du', '1765 – 1820', C, 1809, 'Đại thi hào, tác giả Truyện Kiều.', ['Nguyễn Du hoàn thành Truyện Kiều']],
  ['Minh Mạng', '1791 – 1841', V, 1831, 'Vua nhà Nguyễn, đẩy mạnh cải cách hành chính và tập trung quyền lực về triều đình.', ['Minh Mạng lên ngôi', 'Cải cách hành chính của Minh Mạng']],
  ['Trương Định', '1820 – 1864', T, 1861, 'Thủ lĩnh phong trào kháng Pháp ở Nam Kỳ sau khi Pháp chiếm Gia Định.', ['Khởi nghĩa Trương Định']],
  ['Hàm Nghi', '1871 – 1944', T, 1885, 'Vị vua trẻ hưởng ứng phong trào Cần Vương năm 1885; về sau bị Pháp bắt và đày sang Algeria.', ['Phong trào Cần Vương', 'Vua Hàm Nghi bị bắt và đày sang Algeria']],
  ['Phan Bội Châu', '1867 – 1940', R, 1904, 'Nhà yêu nước khởi xướng phong trào Đông Du, đưa thanh niên sang Nhật học tập.', ['Phong trào Đông Du']],
  ['Phan Châu Trinh', '1872 – 1926', R, 1906, 'Nhà yêu nước chủ trương mở mang dân trí, dân quyền; gắn với phong trào Duy Tân.', ['Phong trào Duy Tân']],
  ['Hồ Chí Minh', '1890 – 1969', R, 1945, 'Lãnh tụ cách mạng, đọc Tuyên ngôn Độc lập ngày 2 tháng 9 năm 1945 và là Chủ tịch nước Việt Nam Dân chủ Cộng hòa.', ['Cách mạng tháng Tám và Tuyên ngôn Độc lập', 'Toàn quốc kháng chiến']],
  ['Võ Nguyên Giáp', '1911 – 2013', T, 1954, 'Đại tướng, tổng chỉ huy chiến dịch Điện Biên Phủ năm 1954.', ['Chiến thắng Điện Biên Phủ']],
]

export const PLACE_KINDS = ['Kinh đô', 'Chiến trường', 'Di tích', 'Thương cảng & đô thị'] as const
export type Kind = typeof PLACE_KINDS[number]
export type PlaceRow = [name: string, region: string, kind: Kind, yearRef: number, summary: string, related: string[]]
const K: Kind = 'Kinh đô', W: Kind = 'Chiến trường', D: Kind = 'Di tích', P: Kind = 'Thương cảng & đô thị'

export const PLACES: PlaceRow[] = [
  ['Cổ Loa', 'Bắc Bộ', K, -257, 'Kinh đô của nhà nước Âu Lạc, nổi tiếng với hệ thống thành đất nhiều vòng; về sau cũng là nơi Ngô Quyền đóng đô.', ['Nhà nước Âu Lạc', 'Ngô Quyền xưng vương']],
  ['Mê Linh', 'Bắc Bộ', D, 40, 'Vùng đất gắn với căn cứ của Hai Bà Trưng trong cuộc khởi nghĩa năm 40.', ['Khởi nghĩa Hai Bà Trưng']],
  ['Luy Lâu', 'Bắc Bộ', P, -179, 'Trung tâm hành chính và buôn bán của Giao Chỉ thời Bắc thuộc; thành Luy Lâu được xây dựng khoảng năm 179 TCN.', ['Thành Luy Lâu được xây dựng']],
  ['Sông Bạch Đằng', 'Bắc Bộ', W, 938, 'Nơi diễn ra các trận thủy chiến lớn năm 938 và 1288, nổi tiếng với thế trận cọc ngầm.', ['Chiến thắng Bạch Đằng', 'Bạch Đằng mùa xuân 1288']],
  ['Hoa Lư', 'Bắc Bộ', K, 968, 'Kinh đô của các triều Đinh và Tiền Lê, trước khi Lý Thái Tổ dời đô ra Thăng Long năm 1010.', ['Đinh Bộ Lĩnh lập nước Đại Cồ Việt', 'Thăng Long được định đô']],
  ['Thăng Long – Hà Nội', 'Bắc Bộ', K, 1010, 'Kinh đô do Lý Thái Tổ định năm 1010, là trung tâm chính trị của nhiều triều đại.', ['Thăng Long được định đô']],
  ['Văn Miếu – Quốc Tử Giám', 'Bắc Bộ', D, 1070, 'Văn Miếu được dựng năm 1070; nơi đây có hệ thống bia tiến sĩ dựng từ thời Lê Thánh Tông.', ['Dựng Văn Miếu', 'Dựng bia tiến sĩ']],
  ['Sông Như Nguyệt', 'Bắc Bộ', W, 1076, 'Phòng tuyến do Lý Thường Kiệt tổ chức để chặn quân Tống năm 1076.', ['Chiến thắng sông Như Nguyệt']],
  ['Thành nhà Hồ', 'Trung Bộ', D, 1400, 'Tòa thành đá ở Thanh Hóa do Hồ Quý Ly xây dựng năm 1397; được UNESCO ghi danh năm 2011.', ['Hồ Quý Ly lập nhà Hồ']],
  ['Lam Sơn', 'Trung Bộ', W, 1418, 'Vùng đất ở Thanh Hóa nơi Lê Lợi dựng cờ khởi nghĩa năm 1418.', ['Khởi nghĩa Lam Sơn']],
  ['Hội An', 'Trung Bộ', P, 1600, 'Thương cảng quan trọng của xứ Đàng Trong, nơi thuyền buôn nhiều nước qua lại.', ['Nguyễn Hoàng vào Thuận Hóa']],
  ['Gia Định – Sài Gòn', 'Nam Bộ', P, 1698, 'Phủ Gia Định được lập năm 1698 dưới thời chúa Nguyễn; về sau là Sài Gòn, trung tâm kinh tế phía Nam.', ['Nguyễn Hữu Cảnh lập phủ Gia Định']],
  ['Đống Đa', 'Bắc Bộ', W, 1789, 'Gò Đống Đa ở Hà Nội gắn với chiến thắng của Quang Trung trước quân Thanh mùa xuân 1789.', ['Chiến thắng Ngọc Hồi – Đống Đa']],
  ['Phú Xuân – Huế', 'Trung Bộ', K, 1802, 'Kinh đô của triều Nguyễn từ năm 1802; quần thể di tích cố đô Huế gồm Hoàng thành và Ngọ Môn.', ['Nguyễn Ánh lên ngôi, lập triều Nguyễn']],
  ['Đà Nẵng', 'Trung Bộ', W, 1858, 'Nơi liên quân Pháp – Tây Ban Nha nổ súng năm 1858, mở đầu cuộc xâm lược Việt Nam.', ['Pháp tấn công Đà Nẵng']],
  ['Quảng trường Ba Đình', 'Bắc Bộ', D, 1945, 'Nơi Chủ tịch Hồ Chí Minh đọc Tuyên ngôn Độc lập ngày 2 tháng 9 năm 1945.', ['Cách mạng tháng Tám và Tuyên ngôn Độc lập']],
  ['Điện Biên Phủ', 'Bắc Bộ', W, 1954, 'Thung lũng ở Tây Bắc, nơi chiến dịch Điện Biên Phủ kết thúc thắng lợi ngày 7 tháng 5 năm 1954.', ['Chiến thắng Điện Biên Phủ']],
]

export type Story = { title: string; kicker: string; intro: string; steps: string[] }
export const STORIES: Story[] = [
  { title: 'Từ Âu Lạc đến thời Bắc thuộc', kicker: 'Thế kỷ III TCN – VI', intro: 'Nhà nước Âu Lạc rơi vào tay Triệu Đà, rồi đất Việt chịu sự cai trị của các triều đại phương Bắc. Những cuộc khởi nghĩa nối tiếp cho thấy ý chí giành lại quyền tự chủ.', steps: ['Nhà nước Âu Lạc', 'Triệu Đà sáp nhập Âu Lạc', 'Nhà Hán đặt quận huyện', 'Khởi nghĩa Hai Bà Trưng', 'Khởi nghĩa Bà Triệu', 'Nhà nước Vạn Xuân'] },
  { title: 'Con đường đến độc lập', kicker: 'Thế kỷ X – XI', intro: 'Từ việc giành quyền tự chủ đến chiến thắng Bạch Đằng, rồi các triều Đinh, Tiền Lê và Lý, đất nước dần xây dựng nhà nước độc lập và định đô ở Thăng Long.', steps: ['Khúc Thừa Dụ giành quyền tự chủ', 'Chiến thắng Bạch Đằng', 'Ngô Quyền xưng vương', 'Đinh Bộ Lĩnh lập nước Đại Cồ Việt', 'Lê Hoàn xưng đế, đại phá quân Tống', 'Lý Thái Tổ lên ngôi', 'Thăng Long được định đô'] },
  { title: 'Ba lần kháng chiến chống Nguyên – Mông', kicker: 'Thế kỷ XIII', intro: 'Đối mặt với đế quốc Mông Cổ, nhà Trần dựa vào sự đoàn kết của triều đình và nhân dân, kết thúc bằng chiến thắng Bạch Đằng năm 1288.', steps: ['Quân Mông Cổ chiếm Thăng Long lần thứ nhất', 'Hội nghị Bình Than', 'Hội nghị Diên Hồng', 'Trần Hưng Đạo đánh bại quân Nguyên', 'Bạch Đằng mùa xuân 1288'] },
  { title: 'Từ Lam Sơn đến thời Lê sơ', kicker: 'Thế kỷ XV', intro: 'Sau thất bại của nhà Hồ và thời thuộc Minh, khởi nghĩa Lam Sơn giành thắng lợi, mở ra triều Lê sơ với nhiều cải cách dưới thời Lê Thánh Tông.', steps: ['Hồ Quý Ly lập nhà Hồ', 'Chiến tranh Minh – Hồ', 'Thời thuộc Minh', 'Khởi nghĩa Lam Sơn', 'Lê Lợi lên ngôi, mở đầu nhà Lê', 'Lê Thánh Tông lên ngôi', 'Ban hành Bộ luật Hồng Đức'] },
  { title: 'Tây Sơn và sự thống nhất đất nước', kicker: 'Thế kỷ XVIII', intro: 'Phong trào Tây Sơn nổi lên giữa cảnh chia cắt Đàng Trong – Đàng Ngoài, đánh bại quân Xiêm và quân Thanh; sau đó Nguyễn Ánh thắng Tây Sơn và lập triều Nguyễn.', steps: ['Phong trào Tây Sơn', 'Tây Sơn chiếm Gia Định', 'Chiến thắng Rạch Gầm – Xoài Mút', 'Nguyễn Huệ xưng đế', 'Chiến thắng Ngọc Hồi – Đống Đa', 'Nguyễn Ánh lên ngôi, lập triều Nguyễn'] },
  { title: 'Từ mất độc lập đến Điện Biên Phủ', kicker: '1858 – 1954', intro: 'Pháp từng bước xâm lược và đặt ách đô hộ; các phong trào yêu nước nối tiếp nhau cho đến khi Cách mạng tháng Tám và kháng chiến chống Pháp thắng lợi ở Điện Biên Phủ.', steps: ['Pháp tấn công Đà Nẵng', 'Hiệp ước Patenôtre', 'Phong trào Cần Vương', 'Đảng Cộng sản Việt Nam thành lập', 'Cách mạng tháng Tám và Tuyên ngôn Độc lập', 'Toàn quốc kháng chiến', 'Chiến thắng Điện Biên Phủ', 'Hiệp định Genève'] },
]

// Tọa độ gần đúng [vĩ độ, kinh độ] để đặt địa danh lên bản đồ (sai số vài km, đủ cho bản đồ cả nước).
export const PLACE_GEO: Record<string, [number, number]> = {
  'Cổ Loa': [21.114, 105.874], 'Mê Linh': [21.19, 105.73], 'Luy Lâu': [21.05, 106.04], 'Sông Bạch Đằng': [20.95, 106.8],
  'Hoa Lư': [20.28, 105.9], 'Thăng Long – Hà Nội': [21.035, 105.84], 'Văn Miếu – Quốc Tử Giám': [21.029, 105.836], 'Sông Như Nguyệt': [21.2, 106.12],
  'Thành nhà Hồ': [20.08, 105.6], 'Lam Sơn': [19.92, 105.32], 'Hội An': [15.88, 108.33], 'Gia Định – Sài Gòn': [10.78, 106.7],
  'Đống Đa': [21.01, 105.83], 'Phú Xuân – Huế': [16.47, 107.58], 'Đà Nẵng': [16.07, 108.22], 'Quảng trường Ba Đình': [21.037, 105.835], 'Điện Biên Phủ': [21.39, 103.02],
}
