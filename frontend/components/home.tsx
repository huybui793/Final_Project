import Link from 'next/link'
import {
  ArrowUpRight,
  Sparkles,
  ScrollText,
  UsersRound,
  Landmark,
  Route,
  LibraryBig,
  MapPin,
  Asterisk,
} from 'lucide-react'
import {getArchiveStats, getHistoricalPeriods, getHistoricalEvents} from '@/lib/api/catalog'
import {PeriodShelf} from './period-shelf'
const features = [
  {
    label: 'Trợ lý học tập',
    title: 'Trò chuyện cùng lịch sử',
    body: 'Đặt câu hỏi và khám phá lịch sử Việt Nam cùng AI.',
    url: '/ai',
    Icon: Sparkles,
  },
  {
    label: 'Dòng thời gian',
    title: 'Một đất nước đổi thay',
    body: 'Theo dõi các sự kiện qua từng thời kỳ.',
    url: '/timeline',
    Icon: Route,
  },
  {
    label: 'Thư viện tư liệu',
    title: 'Những dấu tích còn lại',
    body: 'Khám phá hình ảnh, văn bản và hiện vật lịch sử.',
    url: '/library',
    Icon: LibraryBig,
  },
]
function Collage() {
  return (
    <div className="collage">
      <div className="backpaper" />
      <figure className="postcard">
        <img src="/hue.webp" alt="Minh họa Ngọ Môn, Kinh thành Huế nhìn từ bên kia hào nước" />
        <span className="photo-label">Dấu vết của thời gian</span>
        <figcaption>
          <span>Ngọ Môn, Kinh thành Huế</span>
          <small>PL. 01 / HUẾ</small>
        </figcaption>
      </figure>
      <figure className="artifact">
        <span className="tape" />
        <img src="/drum.webp" alt="Trống đồng Đông Sơn" />
        <figcaption>
          Trống đồng Đông Sơn<small>HIỆN VẬT &nbsp; / &nbsp; ĐS. 001</small>
        </figcaption>
      </figure>
      <small className="credit">
        <MapPin size={11} /> Cố đô Huế · Tư liệu minh họa
      </small>
    </div>
  )
}
export default async function Home() {
  const [stats, periods, events] = await Promise.all([
    getArchiveStats(),
    getHistoricalPeriods(),
    getHistoricalEvents(),
  ])
  return (
    <main>
      <section className="hero-zone">
        <div className="wrap hero">
          <div className="hero-copy">
            <div className="eyebrow">
              <Asterisk size={18} /> Lịch sử Việt Nam
            </div>
            <h1>
              Dòng chảy
              <br />
              lịch sử Việt Nam
            </h1>
            <p>
              Lần theo những con người, vùng đất và biến cố đã làm nên Việt Nam. Mỗi dấu mốc mở ra một câu
              chuyện.
            </p>
            <div className="actions">
              <Link className="btn primary" href="/ai">
                <Sparkles size={16} /> Hỏi trợ lý AI
              </Link>
              <Link className="btn" href="/timeline">
                Khám phá dòng thời gian <ArrowUpRight size={16} />
              </Link>
            </div>
            <div className="stats">
              {[ScrollText, UsersRound, Landmark].map((Icon, i) => (
                <span key={i}>
                  <Icon />
                  <b>{stats[i]}</b> {['sự kiện', 'nhân vật', 'địa danh & tư liệu'][i]}
                </span>
              ))}
            </div>
          </div>
          <Collage />
        </div>
      </section>
      <div className="wrap">
        <section className="features" aria-label="Khám phá Sử Việt">
          {features.map(({url, label, title, body, Icon}) => (
            <Link key={url} href={url}>
              <div className="feature-meta">
                <span className="icon-well">
                  <Icon size={19} />
                </span>
                <small>{label}</small>
                <ArrowUpRight className="jump" size={17} />
              </div>
              <h3>{title}</h3>
              <p>{body}</p>
            </Link>
          ))}
        </section>
        <PeriodShelf periods={periods} />
        <section className="events">
          <div className="eyebrow">Tuyển chọn từ kho sử</div>
          <h2>Sự kiện nổi bật</h2>
          <p>Những dấu mốc đã làm thay đổi vận mệnh đất nước.</p>
          <div className="event-grid">
            {events.slice(0, 6).map((e, i) => (
              <Link key={e.id} href={'/timeline?id=' + e.id} className={'event-card e' + i}>
                <img src={e.image} loading="lazy" alt="" />
                <div>
                  <small>
                    {e.date} · {e.period}
                  </small>
                  <h3>{e.title}</h3>
                  <p>{e.description}</p>
                  <ArrowUpRight size={16} />
                </div>
              </Link>
            ))}
          </div>
        </section>
        <section className="closing">
          <div className="eyebrow">Góc suy ngẫm</div>
          <h2>
            Mỗi câu chuyện,
            <br />
            <i>một điểm tựa.</i>
          </h2>
          <p>Hiểu quá khứ để nhìn rõ hiện tại và tự tin bước tới tương lai.</p>
          <Link className="btn primary" href="/ai">
            Hỏi trợ lý AI <ArrowUpRight size={16} />
          </Link>
        </section>
      </div>
    </main>
  )
}
