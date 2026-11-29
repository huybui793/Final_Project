'use client'
import {useEffect, useState} from 'react'
import {Copy} from 'lucide-react'
import {adminGetStudent, adminGetStudents} from '@/lib/api/admin'
import type {AdminStudent, StudentDetail} from '@/lib/types'
import {Heatmap, Histogram, Trend} from '@/components/admin-charts'
import {TopicBar} from './results'

const TZ = 'Asia/Ho_Chi_Minh'
const fmtDT = (s?: string | null) =>
  s
    ? new Date(s).toLocaleString('vi-VN', {
        timeZone: TZ,
        hour: '2-digit',
        minute: '2-digit',
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
      })
    : '—'
const fmtDay = (s?: string | null) => (s ? `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}` : '—')
const pctClass = (p: number | null) => (p === null ? '' : p < 50 ? 'low' : p >= 80 ? 'high' : '')
type Filter = 'all' | 'late' | 'pending' | 'ok'
type Sel = {id: string; loading?: boolean; data?: StudentDetail; error?: string}

export function AdminStudents() {
  const [rows, setRows] = useState<AdminStudent[] | null>(null)
  const [error, setError] = useState('')
  const [q, setQ] = useState('')
  const [filter, setFilter] = useState<Filter>('all')
  const [sel, setSel] = useState<Sel | null>(null)

  useEffect(() => {
    let alive = true
    adminGetStudents().then(r => {
      if (!alive) return
      if (r.error) setError(r.error)
      else setRows(r.data ?? [])
    })
    return () => {
      alive = false
    }
  }, [])

  async function open(id: string) {
    setSel({id, loading: true})
    const r = await adminGetStudent(id)
    setSel({id, data: r.data, error: r.error})
  }

  // Dán đủ mã tài khoản (ID) thì mở thẳng hồ sơ
  useEffect(() => {
    const t = q.trim().toLowerCase()
    if (!rows || t.length < 36) return
    const hit = rows.find(s => s.id.toLowerCase() === t)
    if (hit) void open(hit.id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q, rows])

  if (error) return <div className="notice">Chưa tải được danh sách học sinh: {error}</div>
  if (!rows) return <p>Đang tải…</p>

  const term = q.trim().toLowerCase()
  const shown = rows.filter(s => {
    if (!(s.name + ' ' + s.email + ' ' + s.id).toLowerCase().includes(term)) return false
    if (filter === 'late') return s.missed > 0
    if (filter === 'pending') return s.pending > 0
    if (filter === 'ok') return s.missed === 0 && s.pending === 0
    return true
  })
  const graded = rows.filter(s => s.avg_percent !== null)
  const classAvg = graded.length
    ? Math.round(graded.reduce((t, s) => t + (s.avg_percent ?? 0), 0) / graded.length)
    : null

  return (
    <>
      <div className="ad-stats">
        <div className="result-stat">
          <small>Học sinh</small>
          <b>{rows.length}</b>
          <p>{rows.filter(s => !s.is_active).length} bị khóa</p>
        </div>
        <div className="result-stat">
          <small>Nợ bài quá hạn</small>
          <b>{rows.filter(s => s.missed > 0).length}</b>
          <p>học sinh có bài đã hết hạn mà chưa làm</p>
        </div>
        <div className="result-stat">
          <small>Còn bài chưa làm</small>
          <b>{rows.filter(s => s.pending > 0).length}</b>
          <p>học sinh còn bài trong hạn</p>
        </div>
        <div className="result-stat">
          <small>Điểm TB cả lớp</small>
          <b>{classAvg === null ? '—' : classAvg + '%'}</b>
          <p>trung bình điểm các học sinh đã làm bài</p>
        </div>
      </div>

      <div className="toolbar">
        <label className="search-field">
          <input
            placeholder="Tìm theo tên, email hoặc mã tài khoản (ID)"
            value={q}
            onChange={e => setQ(e.target.value)}
          />
        </label>
        <div className="chips">
          {(
            [
              ['all', 'Tất cả'],
              ['late', 'Quá hạn chưa làm'],
              ['pending', 'Còn bài chưa làm'],
              ['ok', 'Đã hoàn thành hết'],
            ] as const
          ).map(([v, t]) => (
            <button
              key={v}
              type="button"
              className={filter === v ? 'chosen' : ''}
              onClick={() => setFilter(v)}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="table-wrap">
        <table className="ad-table">
          <thead>
            <tr>
              <th>Học sinh</th>
              <th>Mã tài khoản</th>
              <th>Điểm TB</th>
              <th>Số ngày học</th>
              <th>Đã làm</th>
              <th>Chưa làm</th>
              <th>Quá hạn</th>
              <th>Nộp gần nhất</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {shown.map(s => (
              <tr key={s.id} className={s.is_active ? '' : 'off'}>
                <td>
                  {s.name}
                  {!s.is_active && (
                    <span className="ad-badge off" style={{marginLeft: 8}}>
                      Đã khóa
                    </span>
                  )}
                  <br />
                  <small className="ad-sub">{s.email || '—'}</small>
                </td>
                <td>
                  <code className="ad-id" title={s.id}>
                    {s.id.slice(0, 8)}
                  </code>
                </td>
                <td className={'ad-pct ' + pctClass(s.avg_percent)}>
                  {s.avg_percent === null ? '—' : s.avg_percent + '%'}
                </td>
                <td>{s.study_days}</td>
                <td>{s.done}</td>
                <td>{s.pending}</td>
                <td className={s.missed > 0 ? 'ad-late' : ''}>{s.missed}</td>
                <td>{fmtDT(s.last_submit)}</td>
                <td>
                  <button className="btn sm" onClick={() => open(s.id)}>
                    Chi tiết
                  </button>
                </td>
              </tr>
            ))}
            {!shown.length && (
              <tr>
                <td colSpan={9} className="empty">
                  Không có học sinh phù hợp.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {sel && (
        <div className="tile" style={{marginTop: 18}}>
          {sel.loading ? (
            <p>Đang tải hồ sơ…</p>
          ) : sel.error ? (
            <p role="alert" style={{color: 'var(--rose)'}}>
              {sel.error}
            </p>
          ) : (
            sel.data && <Detail d={sel.data} onClose={() => setSel(null)} />
          )}
        </div>
      )}
    </>
  )
}

function Detail({d, onClose}: {d: StudentDetail; onClose: () => void}) {
  const [copied, setCopied] = useState(false)
  function copy() {
    navigator.clipboard
      ?.writeText(d.id)
      .then(() => {
        setCopied(true)
        setTimeout(() => setCopied(false), 1500)
      })
      .catch(() => {})
  }
  return (
    <>
      <div className="section-row">
        <h3>
          {d.name}
          <small className="ad-sub"> · {d.email || '—'}</small>
        </h3>
        <button className="btn sm" onClick={onClose}>
          Đóng
        </button>
      </div>
      <p style={{margin: '0 0 14px'}}>
        Mã tài khoản: <code className="ad-id">{d.id}</code>{' '}
        <button className="btn sm" onClick={copy}>
          <Copy size={13} />
          {copied ? 'Đã sao chép' : 'Sao chép'}
        </button>
      </p>

      <div className="ad-stats">
        <div className="result-stat">
          <small>Số ngày học</small>
          <b>{d.study_days}</b>
          <p>{d.first_activity ? `từ ${fmtDay(d.first_activity)}` : 'chưa nộp bài nào'}</p>
        </div>
        <div className="result-stat">
          <small>Chuỗi ngày liên tiếp</small>
          <b>{d.streak}</b>
          <p>{d.last_activity ? `học gần nhất ${fmtDay(d.last_activity)}` : '—'}</p>
        </div>
        <div className="result-stat">
          <small>Lượt làm bài</small>
          <b>{d.attempts}</b>
          <p>cả bài kiểm tra và luyện tập</p>
        </div>
        <div className="result-stat">
          <small>Điểm trung bình</small>
          <b className={'ad-pct ' + pctClass(d.avg_percent)}>
            {d.avg_percent === null ? '—' : d.avg_percent + '%'}
          </b>
          <p>{d.done.length} bài kiểm tra đã làm</p>
        </div>
      </div>

      <div className="ad-charts">
        <div>
          <h3 className="ad-h">Phân bố điểm các bài đã làm</h3>
          {d.done.length === 0 ? (
            <p className="ad-sub">Chưa có bài kiểm tra nào được nộp.</p>
          ) : (
            <Histogram data={d.distribution} unit="%" />
          )}
        </div>
        <div>
          <h3 className="ad-h">Xu hướng điểm</h3>
          <Trend data={d.trend} />
        </div>
      </div>

      <h3 className="ad-h">Tỉ lệ đúng theo giai đoạn lịch sử</h3>
      {!d.topics?.length ? (
        <p className="ad-sub">Chưa đủ dữ liệu: học sinh cần làm thêm bài để phân tích theo giai đoạn.</p>
      ) : (
        <div className="topic-bars">
          {d.topics.map(t => (
            <TopicBar key={t.topic} stat={t} weak={!!d.weak_topics?.some(w => w.topic === t.topic)} />
          ))}
        </div>
      )}

      <h3 className="ad-h">Hoạt động 12 tuần gần đây</h3>
      <Heatmap data={d.activity} />
      <p className="ad-sub" style={{marginTop: 6}}>
        Mỗi ô là một ngày (cột theo tuần, hàng từ thứ Hai đến Chủ nhật), ô càng đậm thì nộp càng nhiều bài.
      </p>

      {d.missed.length > 0 && (
        <>
          <h3 className="ad-h">Quá hạn chưa làm ({d.missed.length})</h3>
          {d.missed.map(m => (
            <div className="ad-row" key={m.id}>
              <span>{m.title}</span>
              <b className="ad-late">
                <small>Hạn nộp {fmtDT(m.deadline)}</small>
              </b>
            </div>
          ))}
        </>
      )}

      {d.pending.length > 0 && (
        <>
          <h3 className="ad-h">Chưa làm, còn hạn ({d.pending.length})</h3>
          {d.pending.map(m => (
            <div className="ad-row" key={m.id}>
              <span>{m.title}</span>
              <small className="ad-sub">
                {m.deadline ? 'Hạn nộp ' + fmtDT(m.deadline) : 'Không giới hạn thời gian'}
              </small>
            </div>
          ))}
        </>
      )}

      <h3 className="ad-h">Đã làm ({d.done.length})</h3>
      {d.done.length === 0 ? (
        <p>Học sinh này chưa nộp bài kiểm tra nào.</p>
      ) : (
        <div className="table-wrap">
          <table className="ad-table">
            <thead>
              <tr>
                <th>Bài kiểm tra</th>
                <th>Điểm</th>
                <th>Tỷ lệ</th>
                <th>Nộp lúc</th>
              </tr>
            </thead>
            <tbody>
              {d.done.map(r => (
                <tr key={r.id}>
                  <td>{r.title}</td>
                  <td>
                    {r.score}/{r.total}
                  </td>
                  <td className={'ad-pct ' + pctClass(r.percent)}>{r.percent}%</td>
                  <td>{fmtDT(r.date)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
