/**
 * Nội dung lịch sử biên soạn sẵn (không lấy từ backend): thời kỳ, sự kiện nổi bật,
 * tư liệu thư viện, nhân vật và địa danh nổi bật. Dùng cho trang chủ, thư viện, tìm kiếm
 * và để sinh bài luyện tập mẫu (lib/data/sample-quizzes.ts).
 */
import {LIBRARY} from './library-data'
import type {Entry, Period, Person} from '../types'

// 7 thời kỳ lớn (thẻ ảnh trên trang chủ và thư viện).
export const ERAS: Period[] = [
  ['Hồng Bàng – Văn Lang', '2879 TCN – 258 TCN', 'plate0'],
  ['Bắc thuộc', '179 TCN – 938', 'plate1'],
  ['Nhà Lý', '1009 – 1225', 'plate2'],
  ['Nhà Trần', '1225 – 1400', 'plate3'],
  ['Nhà Lê', '1428 – 1789', 'plate4'],
  ['Nhà Nguyễn', '1802 – 1945', 'hue'],
  ['Việt Nam hiện đại', '1945 – Nay', 'plate5'],
].map(([title, date, image], i) => ({id: String(i), title, date, image: `/${image}.webp`}))

// Sự kiện nổi bật trên trang chủ (dòng thời gian đầy đủ nằm trong timeline-data.ts).
export const HIGHLIGHT_EVENTS: Entry[] = (
  [
    [
      938,
      'Chiến thắng Bạch Đằng',
      'Bắc thuộc',
      'Chiến tranh',
      'Ngô Quyền đánh bại quân Nam Hán trên sông Bạch Đằng, mở ra thời kỳ độc lập lâu dài.',
    ],
    [
      1010,
      'Thăng Long được định đô',
      'Nhà Lý',
      'Chính trị',
      'Lý Thái Tổ dời đô từ Hoa Lư ra Đại La và đổi tên thành Thăng Long.',
    ],
    [
      1258,
      'Ba lần kháng chiến chống Nguyên – Mông',
      'Nhà Trần',
      'Chiến tranh',
      'Trong các năm 1258, 1285 và 1287–1288, quân dân Đại Việt bảo vệ nền độc lập dưới triều Trần.',
    ],
    [
      1418,
      'Khởi nghĩa Lam Sơn',
      'Thời thuộc Minh',
      'Chiến tranh',
      'Lê Lợi dựng cờ khởi nghĩa tại Lam Sơn, Thanh Hóa. Sau mười năm, cuộc khởi nghĩa giành thắng lợi.',
    ],
    [
      1954,
      'Chiến thắng Điện Biên Phủ',
      'Việt Nam hiện đại',
      'Chiến tranh',
      'Ngày 7 tháng 5 năm 1954, chiến dịch Điện Biên Phủ kết thúc thắng lợi sau 56 ngày đêm.',
    ],
    [
      1975,
      'Đại thắng mùa Xuân',
      'Việt Nam hiện đại',
      'Chính trị',
      'Ngày 30 tháng 4 đánh dấu miền Nam được giải phóng, mở đường cho thống nhất đất nước.',
    ],
    [
      40,
      'Khởi nghĩa Hai Bà Trưng',
      'Bắc thuộc',
      'Chiến tranh',
      'Trưng Trắc và Trưng Nhị phất cờ khởi nghĩa tại Hát Môn.',
    ],
    [
      248,
      'Khởi nghĩa Bà Triệu',
      'Bắc thuộc',
      'Chiến tranh',
      'Triệu Thị Trinh lãnh đạo cuộc khởi nghĩa chống chính quyền Đông Ngô.',
    ],
    [
      544,
      'Thành lập nước Vạn Xuân',
      'Bắc thuộc',
      'Chính trị',
      'Lý Bí lên ngôi hoàng đế, đặt quốc hiệu Vạn Xuân.',
    ],
    [
      968,
      'Đại Cồ Việt ra đời',
      'Nhà Đinh',
      'Triều đại',
      'Đinh Bộ Lĩnh thống nhất đất nước, định đô tại Hoa Lư.',
    ],
    [1009, 'Khởi đầu triều Lý', 'Nhà Lý', 'Triều đại', 'Lý Công Uẩn lên ngôi, mở đầu triều đại nhà Lý.'],
    [
      1049,
      'Dựng chùa Diên Hựu',
      'Nhà Lý',
      'Văn hóa',
      'Lý Thái Tông cho dựng chùa Diên Hựu, gắn với kiến trúc Liên Hoa Đài.',
    ],
    [
      1070,
      'Dựng Văn Miếu',
      'Nhà Lý',
      'Văn hóa',
      'Văn Miếu được xây tại Thăng Long dưới triều Lý Thánh Tông.',
    ],
    [
      1075,
      'Khoa thi Nho học đầu tiên',
      'Nhà Lý',
      'Xã hội',
      'Triều đình tổ chức khoa thi Minh kinh bác học và Nho học tam trường.',
    ],
    [
      1225,
      'Mở đầu vương triều Trần',
      'Nhà Trần',
      'Triều đại',
      'Trần Cảnh lên ngôi, mở ra một giai đoạn mới trong lịch sử Đại Việt.',
    ],
    [
      1288,
      'Bạch Đằng mùa xuân 1288',
      'Nhà Trần',
      'Chiến tranh',
      'Trần Hưng Đạo chỉ huy trận quyết chiến trên sông Bạch Đằng.',
    ],
    [
      1428,
      'Bình Ngô đại cáo',
      'Nhà Lê',
      'Văn hóa',
      'Nguyễn Trãi thay lời Lê Lợi viết bản cáo tuyên bố thắng lợi của khởi nghĩa Lam Sơn.',
    ],
    [
      1484,
      'Dựng bia tiến sĩ',
      'Nhà Lê',
      'Văn hóa',
      'Lê Thánh Tông cho dựng bia ghi danh người đỗ đại khoa tại Văn Miếu.',
    ],
    [
      1802,
      'Thành lập triều Nguyễn',
      'Nhà Nguyễn',
      'Triều đại',
      'Nguyễn Ánh lên ngôi, lấy niên hiệu Gia Long, đặt kinh đô tại Phú Xuân.',
    ],
    [
      1945,
      'Tuyên ngôn Độc lập',
      'Việt Nam hiện đại',
      'Chính trị',
      'Ngày 2 tháng 9, Chủ tịch Hồ Chí Minh đọc Tuyên ngôn Độc lập tại quảng trường Ba Đình.',
    ],
    [
      1986,
      'Khởi đầu công cuộc Đổi mới',
      'Việt Nam hiện đại',
      'Kinh tế',
      'Đại hội VI đề ra đường lối Đổi mới, mở ra giai đoạn phát triển kinh tế mới.',
    ],
  ] as [number, string, string, string, string][]
).map(([year, title, period, category, description], i) => ({
  id: `e${i}`,
  year,
  title,
  period,
  category,
  description,
  date: String(year),
  image: ERAS.find(p => p.title === period)?.image || '/etching.webp',
  source: 'Sử Việt · Biên soạn học tập',
}))

// Tư liệu trong thư viện.
export const LIBRARY_ITEMS: Entry[] = LIBRARY.map(
  ([title, category, period, date, description, related], i) => ({
    id: `r${i}`,
    title,
    category,
    period,
    date,
    description,
    related,
    year: 0,
    image: ERAS.find(p => p.title === period)?.image || '/etching.webp',
    source: 'Bộ sưu tập Sử Việt · Hình minh họa theo thời kỳ',
  }),
)

// Nhân vật / địa danh nổi bật cho trang "atlas" (khác danh sách đầy đủ trong library-hub-data.ts).
export const FEATURED_PEOPLE: Person[] = [
  'Ngô Quyền',
  'Lý Thái Tổ',
  'Trần Hưng Đạo',
  'Lê Lợi',
  'Nguyễn Trãi',
  'Trưng Trắc',
  'Trưng Nhị',
  'Triệu Thị Trinh',
  'Lý Bí',
  'Hồ Chí Minh',
].map((name, i) => ({name, description: HIGHLIGHT_EVENTS[[0, 1, 15, 3, 16, 6, 6, 7, 8, 19][i]].description}))
export const FEATURED_PLACES: Person[] = [
  {name: 'Điện Biên Phủ', description: HIGHLIGHT_EVENTS[4].description},
  {name: 'Thăng Long', description: HIGHLIGHT_EVENTS[1].description},
  {name: 'Hoa Lư', description: HIGHLIGHT_EVENTS[9].description},
  {name: 'Huế', description: HIGHLIGHT_EVENTS[18].description},
]
