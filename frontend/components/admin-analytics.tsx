'use client'
import {useEffect, useState} from 'react'
import {adminGetAnalytics} from '@/lib/api/admin'
import type {AdminAnalytics} from '@/lib/types'
import {Histogram} from '@/components/admin-charts'

const dm = (s: string) => s.slice(8, 10) + '/' + s.slice(5, 7)
const pct = (v: number | null) => (v === null ? '—' : v + '%')

export function AdminAnalytics() {
  const [examId, setExamId] = useState('')
  const [d, setD] = useState<AdminAnalytics | null>(null)
  const [err, setErr] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let alive = true
    setLoading(true)
    adminGetAnalytics(examId).then(r => {
      if (!alive) return
      setLoading(false)
      if (r.error) setErr(r.error)
      else {
        setErr('')
        setD(r.data ?? null)
      }
    })
    return () => {
      alive = false
    }
  }, [examId])

  if (err && !d) return <div className="notice">Chưa tải được dữ liệu phân tích: {err}</div>
  if (!d) return <p>Đang tải…</p>

  const s = d.scope
  const maxDay = Math.max(1, ...d.daily_active.map(x => x.count))
  const first = d.daily_active[0]?.date,
    last = d.daily_active[d.daily_active.length - 1]?.date

  return (
    <>
      <div className="ad-controls">
        <label className="ad-ctl">
          Phạm vi
          <select value={examId} onChange={e => setExamId(e.target.value)}>
            <option value="">Tất cả bài kiểm tra</option>
            {d.exams.map(e => (
              <option key={e.id} value={e.id}>
                {e.title}
              </option>
            ))}
          </select>
        </label>
        {loading && <small className="ad-sub">Đang cập nhật…</small>}
      </div>
      {err && (
        <div className="notice" style={{marginBottom: 14}}>
          {err}
        </div>
      )}

      <div className="ad-stats">
        <div className="result-stat">
          <small>Lượt nộp bài</small>
          <b>{s.count}</b>
          <p>mỗi học sinh tính một lần cho mỗi bài</p>
        </div>
        <div className="result-stat">
          <small>Điểm trung bình</small>
          <b>{pct(s.avg)}</b>
          <p>trung vị {pct(s.median)}</p>
        </div>
        <div className="result-stat">
          <small>Cao nhất · thấp nhất</small>
          <b>{s.max === null ? '—' : `${s.max}% · ${s.min}%`}</b>
          <p>trong phạm vi đang xem</p>
        </div>
        <div className="result-stat">
          <small>Tỷ lệ đạt</small>
          <b>{pct(s.pass_rate)}</b>
          <p>số bài đạt từ 50% trở lên</p>
        </div>
      </div>

      <div className="tile" style={{marginTop: 18}}>
        <h3 style={{margin: '0 0 4px'}}>Phân bố điểm</h3>
        <p style={{margin: '0 0 14px', fontSize: 13}}>
          Số lượt nộp bài theo từng mức điểm (%). Cột đỏ: dưới 50%, cột xanh: từ 80% trở lên.
        </p>
        {s.count === 0 ? (
          <p>Chưa có bài nộp nào trong phạm vi này.</p>
        ) : (
          <Histogram data={d.distribution} unit="%" />
        )}
      </div>

      <div className="ad-grid2">
        <div className="tile">
          <h3 style={{margin: '0 0 4px'}}>Số ngày học của học sinh</h3>
          <p style={{margin: '0 0 14px', fontSize: 13}}>
            Số học sinh theo số ngày có nộp bài
            {d.study_days.avg !== null && ` · trung bình ${d.study_days.avg} ngày/học sinh`}.
          </p>
          <Histogram data={d.study_days.buckets} />
        </div>
        <div className="tile">
          <h3 style={{margin: '0 0 4px'}}>Học sinh hoạt động mỗi ngày</h3>
          <p style={{margin: '0 0 14px', fontSize: 13}}>Số học sinh có nộp bài, 30 ngày gần đây.</p>
          <div className="ad-daily">
            {d.daily_active.map(x => (
              <div
                key={x.date}
                title={`${dm(x.date)}: ${x.count} học sinh`}
                style={{height: `${Math.max(2, (x.count / maxDay) * 100)}%`}}
              />
            ))}
          </div>
          <div className="ad-axis">
            <span>{first && dm(first)}</span>
            <span>{last && dm(last)}</span>
          </div>
        </div>
      </div>
    </>
  )
}
