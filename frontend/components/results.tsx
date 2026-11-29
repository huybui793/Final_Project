import Link from 'next/link'
import type {Progress, Result, TopicStat} from '@/lib/types'

const DAY_MS = 86400000

/** Ngày "YYYY-MM-DD" theo giờ Việt Nam. */
const vnDay = (iso: string) => new Date(iso).toLocaleDateString('sv-SE', {timeZone: 'Asia/Ho_Chi_Minh'})

/** Số ngày học liên tiếp, tính từ ngày học gần nhất trở về trước. */
function streakOf(rows: Result[]): number {
  const days = [...new Set(rows.map(r => vnDay(r.date)))].sort().reverse()
  let streak = days.length ? 1 : 0
  for (let i = 1; i < days.length; i++) {
    if (Date.parse(days[i - 1]) - Date.parse(days[i]) !== DAY_MS) break
    streak++
  }
  return streak
}

function percent(score: number, total: number) {
  return Math.round((score / Math.max(1, total)) * 100)
}

type Props = {rows: Result[]; account?: boolean; progress?: Progress | null}

export function Results({rows, account = false, progress = null}: Props) {
  const score = rows.reduce((n, r) => n + r.score, 0)
  const total = rows.reduce((n, r) => n + r.total, 0)
  const weakest = [...rows].sort((a, b) => a.score / a.total - b.score / b.total)[0]
  const stats: [string, string | number][] = [
    ['Bài đã hoàn thành', rows.length],
    ['Tỷ lệ trả lời đúng', `${percent(score, total)}%`],
    ['Chuỗi ngày học gần nhất', `${streakOf(rows)} ngày`],
  ]

  return (
    <>
      <p className="muted">
        {account
          ? 'Kết quả luyện tập được lưu theo tài khoản của bạn.'
          : 'Kết quả chỉ được lưu tạm trên trình duyệt này. Đăng nhập để lưu theo tài khoản và xem phân tích theo giai đoạn.'}
      </p>
      <div className="tile-grid">
        {stats.map(([label, value]) => (
          <div className="result-stat" key={label}>
            <small>{label}</small>
            <b>{value}</b>
          </div>
        ))}
      </div>

      {progress && <TopicProgress progress={progress} />}

      <section className="period-section">
        <div className="eyebrow">Nhật ký học tập</div>
        <h2>Hoạt động gần đây</h2>
        {rows.length === 0 ? (
          <p className="empty">Bạn chưa làm bài nào. Hãy thử một bài luyện tập để bắt đầu.</p>
        ) : (
          <div className="list-catalog">
            {rows.map((r, i) => (
              <article className="collection-card" key={i}>
                <div className="collection-info">
                  <small>{new Date(r.date).toLocaleDateString('vi-VN')}</small>
                  <h3>{r.title}</h3>
                  <p>
                    {r.score}/{r.total} câu đúng
                  </p>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="tile mt-6">
        <small>Gợi ý ôn tập</small>
        <h3>{weakest?.title || 'Những dấu mốc lịch sử'}</h3>
        <p>
          {weakest
            ? 'Ôn lại bài có tỷ lệ trả lời đúng thấp nhất để củng cố kiến thức.'
            : 'Bắt đầu với bài luyện tập cơ bản về các dấu mốc lịch sử.'}
        </p>
        <Link className="btn" href="/practice">
          Luyện tập tiếp →
        </Link>
      </section>
    </>
  )
}

/** Tỉ lệ đúng theo giai đoạn lịch sử; giai đoạn yếu được đánh dấu kèm câu hỏi gợi ý cho trợ lý AI. */
function TopicProgress({progress}: {progress: Progress}) {
  const weak = new Set(progress.weak_topics.map(t => t.topic))
  if (!progress.topics.length) {
    return (
      <section className="period-section">
        <div className="eyebrow">Theo giai đoạn lịch sử</div>
        <h2>Bạn mạnh, yếu ở đâu?</h2>
        <p className="empty">Làm thêm vài bài để hệ thống phân tích được giai đoạn nào bạn còn yếu.</p>
      </section>
    )
  }
  return (
    <section className="period-section">
      <div className="eyebrow">Theo giai đoạn lịch sử</div>
      <h2>Bạn mạnh, yếu ở đâu?</h2>
      <p className="muted">Dựa trên {progress.answered} câu bạn đã làm.</p>
      <div className="topic-bars">
        {progress.topics.map(t => (
          <TopicBar key={t.topic} stat={t} weak={weak.has(t.topic)} />
        ))}
      </div>
      {progress.suggestions.length > 0 && weak.size > 0 && (
        <div className="tile mt-6">
          <small>Hỏi trợ lý để ôn phần còn yếu</small>
          <div className="chips">
            {progress.suggestions.slice(0, 4).map(q => (
              <Link key={q} className="btn" href={'/ai?q=' + encodeURIComponent(q)}>
                {q}
              </Link>
            ))}
          </div>
        </div>
      )}
    </section>
  )
}

export function TopicBar({stat, weak}: {stat: TopicStat; weak: boolean}) {
  return (
    <div className={'topic-bar' + (weak ? ' weak' : '')}>
      <div className="topic-bar-head">
        <span>
          {stat.topic}
          {weak && <em> · cần ôn thêm</em>}
        </span>
        <span>
          {stat.correct}/{stat.total} câu · <b>{stat.percent}%</b>
        </span>
      </div>
      <div className="meter" aria-label={`${stat.topic}: đúng ${stat.percent}%`}>
        <span style={{width: `${stat.percent}%`}} />
      </div>
    </div>
  )
}
