'use client'
import {useEffect, useMemo, useRef, useState} from 'react'
import {adminGetInsights} from '@/lib/api/admin'
import type {AdminInsights, AdminOverview} from '@/lib/types'

const TZ = 'Asia/Ho_Chi_Minh'
const fmtDT = (s: string) =>
  new Date(s).toLocaleString('vi-VN', {
    timeZone: TZ,
    hour: '2-digit',
    minute: '2-digit',
    day: '2-digit',
    month: '2-digit',
  })
const dm = (s: string) => s.slice(8, 10) + '/' + s.slice(5, 7)
const pct = (v: number | null | undefined) => (v === null || v === undefined ? '—' : v + '%')
const tone = (p: number | null) => (p === null ? '' : p < 50 ? 'low' : p >= 80 ? 'high' : '')

/** Làm tròn trần trục tung lên một số "đẹp" (4, 5, 10, 20, 50...). */
function niceMax(v: number) {
  if (v <= 4) return 4
  const p = Math.pow(10, Math.floor(Math.log10(v)))
  for (const m of [1, 2, 5, 10]) if (v <= m * p) return m * p
  return v
}

/* ---------- KPI ---------- */
type KpiItem = {label: string; value: string | number; sub: string; tone?: 'low' | 'high' | ''}
function KpiStrip({items}: {items: KpiItem[]}) {
  return (
    <div className="dash-kpis">
      {items.map(k => (
        <div className="dash-kpi" key={k.label}>
          <span>{k.label}</span>
          <b className={k.tone ?? ''}>{k.value}</b>
          <em>{k.sub}</em>
        </div>
      ))}
    </div>
  )
}

/* ---------- Biểu đồ đường/vùng: lượt nộp theo ngày ---------- */
function DailyChart({data}: {data: {date: string; count: number}[]}) {
  const [hover, setHover] = useState<number | null>(null)
  const [W, setW] = useState(640)
  const box = useRef<HTMLDivElement>(null)
  // Vẽ theo bề rộng thật của khung để chữ trục không bị co nhỏ trên màn hình hẹp.
  useEffect(() => {
    const el = box.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(([e]) => setW(Math.max(260, Math.round(e.contentRect.width))))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  const H = 210,
    L = 34,
    R = 12,
    T = 12,
    B = 26
  const n = data.length
  const total = data.reduce((a, d) => a + d.count, 0)
  const ymax = niceMax(Math.max(0, ...data.map(d => d.count)))
  const x = (i: number) => L + (n < 2 ? 0 : (i * (W - L - R)) / (n - 1))
  const y = (v: number) => T + (1 - v / ymax) * (H - T - B)
  const ticks = [0, ymax / 2, ymax]
  const step = Math.max(1, Math.ceil((n - 1) / 4))
  const xl: number[] = []
  for (let i = 0; i < n - 1; i += step) if (i === 0 || n - 1 - i >= Math.max(2, step - 1)) xl.push(i)
  if (n) xl.push(n - 1)
  const line = data.map((d, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(d.count).toFixed(1)}`).join(' ')
  const area = n ? `${line} L${x(n - 1).toFixed(1)},${y(0)} L${x(0).toFixed(1)},${y(0)} Z` : ''

  function move(e: React.PointerEvent<SVGSVGElement>) {
    const r = e.currentTarget.getBoundingClientRect()
    const px = ((e.clientX - r.left) / r.width) * W
    const i = Math.round((px - L) / ((W - L - R) / Math.max(1, n - 1)))
    setHover(Math.max(0, Math.min(n - 1, i)))
  }
  const h = hover === null ? null : data[hover]

  return (
    <div className="dash-plot" ref={box}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        height={H}
        role="img"
        aria-label={`Lượt nộp bài theo ngày, tổng ${total} lượt`}
        onPointerMove={move}
        onPointerLeave={() => setHover(null)}
      >
        {ticks.map(t => (
          <g key={t}>
            <line className="dash-grid" x1={L} x2={W - R} y1={y(t)} y2={y(t)} />
            <text className="dash-tick" x={L - 8} y={y(t) + 4} textAnchor="end">
              {t}
            </text>
          </g>
        ))}
        {n > 0 && (
          <>
            <path d={area} className="dash-area" />
            <path d={line} className="dash-line" />
          </>
        )}
        {xl.map(i => (
          <text
            key={i}
            className="dash-tick"
            x={x(i)}
            y={H - 6}
            textAnchor={i === 0 ? 'start' : i === n - 1 ? 'end' : 'middle'}
          >
            {dm(data[i].date)}
          </text>
        ))}
        {hover !== null && h && (
          <>
            <line className="dash-cross" x1={x(hover)} x2={x(hover)} y1={T} y2={y(0)} />
            <circle className="dash-dot" cx={x(hover)} cy={y(h.count)} r={5} />
          </>
        )}
        <rect x={L} y={0} width={W - L - R} height={H - B + 8} fill="transparent" />
      </svg>
      {hover !== null && h && (
        <div
          className={'dash-tip' + (x(hover) / W > 0.7 ? ' flip' : '')}
          style={{left: `${(x(hover) / W) * 100}%`}}
        >
          <small>{dm(h.date)}</small>
          <b>{h.count}</b> lượt nộp
        </div>
      )}
      {total === 0 && <p className="dash-empty">Chưa có lượt nộp bài nào trong 14 ngày qua.</p>}
    </div>
  )
}

/* ---------- Cột đứng: phân bố điểm ---------- */
function ScoreBars({data}: {data: {label: string; count: number}[]}) {
  const max = Math.max(1, ...data.map(d => d.count))
  const total = data.reduce((a, d) => a + d.count, 0)
  return (
    <div className="dash-plot">
      <div className="dash-cols" role="img" aria-label="Phân bố điểm">
        {data.map((d, i) => (
          <div
            className="dash-col"
            key={d.label}
            data-tip={`${d.label}: ${d.count} lượt (${total ? Math.round((d.count / total) * 100) : 0}%)`}
          >
            <span className="dash-val">{d.count}</span>
            <div className="dash-colbar">
              <i
                className={i === 0 ? 'low' : i === data.length - 1 ? 'high' : ''}
                style={{height: `${Math.max(d.count ? 4 : 0, (d.count / max) * 100)}%`}}
              />
            </div>
            <small>{d.label}</small>
          </div>
        ))}
      </div>
      {total === 0 && <p className="dash-empty">Chưa có điểm nào để thống kê.</p>}
    </div>
  )
}

/* ---------- Thanh ngang: theo từng bài kiểm tra ---------- */
function ExamBars({rows}: {rows: AdminOverview['exams_brief']}) {
  const [by, setBy] = useState<'completion' | 'avg_percent'>('completion')
  const sorted = useMemo(() => [...rows].sort((a, b) => (a[by] ?? -1) - (b[by] ?? -1)), [rows, by])
  return (
    <>
      <div className="dash-seg" role="group" aria-label="Sắp xếp">
        <button className={by === 'completion' ? 'on' : ''} onClick={() => setBy('completion')}>
          Hoàn thành
        </button>
        <button className={by === 'avg_percent' ? 'on' : ''} onClick={() => setBy('avg_percent')}>
          Điểm TB
        </button>
      </div>
      {rows.length === 0 ? (
        <p className="dash-empty static">Chưa có bài kiểm tra nào.</p>
      ) : (
        <div className="dash-exams">
          <div className="dash-exam head">
            <span>Bài</span>
            <span>Hoàn thành</span>
            <span>Nộp</span>
            <span>Điểm TB</span>
          </div>
          {sorted.map(e => (
            <div
              className="dash-exam"
              key={e.id}
              data-tip={`${e.title}: ${e.completion}% hoàn thành, ${e.submitted} bài nộp`}
            >
              <span className="name" title={e.title}>
                {e.title}
              </span>
              <span className="track">
                <i style={{width: `${Math.max(e.completion ? 2 : 0, e.completion)}%`}} />
                <b>{e.completion}%</b>
              </span>
              <span className="num">{e.submitted}</span>
              <span className={'num ' + tone(e.avg_percent)}>{pct(e.avg_percent)}</span>
            </div>
          ))}
        </div>
      )}
    </>
  )
}

/* ---------- Xếp hạng học sinh ---------- */
function Ranking({top, low}: {top: AdminOverview['top']; low: AdminOverview['struggling']}) {
  const [mode, setMode] = useState<'top' | 'low'>('top')
  const list = mode === 'top' ? top : low
  return (
    <>
      <div className="dash-seg" role="group" aria-label="Xếp hạng">
        <button className={mode === 'top' ? 'on' : ''} onClick={() => setMode('top')}>
          Cao nhất
        </button>
        <button className={mode === 'low' ? 'on' : ''} onClick={() => setMode('low')}>
          Cần hỗ trợ
        </button>
      </div>
      {list.length === 0 ? (
        <p className="dash-empty static">
          {mode === 'top' ? 'Chưa có dữ liệu.' : 'Chưa có học sinh nào dưới 50% điểm trung bình.'}
        </p>
      ) : (
        <div className="dash-rank">
          {list.map((s, i) => (
            <div key={i} data-tip={`${s.name}: ${s.avg_percent}% · ${s.exams_done} bài`}>
              <span className="name">{s.name}</span>
              <span className="track">
                <i className={mode === 'low' ? 'low' : 'high'} style={{width: `${s.avg_percent}%`}} />
              </span>
              <b>{s.avg_percent}%</b>
            </div>
          ))}
        </div>
      )}
    </>
  )
}

/* ---------- Cần chú ý ---------- */
function Attention({d}: {d: AdminInsights}) {
  const groups: {title: string; items: {key: string; text: string; val: string}[]}[] = [
    {
      title: 'Sắp hết hạn (48 giờ tới)',
      items: d.closing_soon.map(c => ({
        key: c.id,
        text: c.title,
        val: `${c.missing} chưa nộp · ${fmtDT(c.deadline)}`,
      })),
    },
    {
      title: 'Nợ bài quá hạn',
      items: d.most_missed.map(s => ({key: s.id, text: s.name, val: `${s.missed} bài`})),
    },
    {
      title: 'Điểm TB dưới 50%',
      items: d.low_scorers.map(s => ({key: s.id, text: s.name, val: `${s.avg_percent}%`})),
    },
    {title: 'Chưa làm bài nào', items: d.never_started.map(s => ({key: s.id, text: s.name, val: ''}))},
  ].filter(g => g.items.length)
  if (!groups.length)
    return <p className="dash-empty static">Chưa có gì cần chú ý. Mọi học sinh đang theo kịp bài.</p>
  return (
    <div className="dash-attn">
      {groups.map(g => (
        <div key={g.title}>
          <h4>
            {g.title}
            <span>{g.items.length}</span>
          </h4>
          {g.items.slice(0, 3).map(i => (
            <p key={i.key}>
              <span>{i.text}</span>
              <b>{i.val}</b>
            </p>
          ))}
          {g.items.length > 3 && <p className="more">+{g.items.length - 3} khác</p>}
        </div>
      ))}
    </div>
  )
}

/* ---------- Trang tổng quan ---------- */
export function AdminDashboard({overview: o}: {overview: AdminOverview | null}) {
  const [ins, setIns] = useState<AdminInsights | null>(null)
  const [insErr, setInsErr] = useState('')
  const alive = useRef(true)
  useEffect(() => {
    alive.current = true
    adminGetInsights().then(r => {
      if (!alive.current) return
      if (r.error) setInsErr(r.error)
      else setIns(r.data ?? null)
    })
    return () => {
      alive.current = false
    }
  }, [])

  if (!o) return <div className="empty">Chưa có dữ liệu tổng quan.</div>

  const kpis: KpiItem[] = [
    {
      label: 'Học sinh',
      value: o.users.student,
      sub: ins ? `${ins.caught_up}/${ins.students} làm đủ bài` : `${o.participating} đã làm bài`,
    },
    {label: 'Hoàn thành', value: ins ? pct(ins.completion_rate) : '—', sub: 'bài nộp / bài được giao'},
    {
      label: 'Điểm trung bình',
      value: pct(o.avg_percent),
      sub: `${o.submissions} lượt nộp`,
      tone: tone(o.avg_percent) as '' | 'low' | 'high',
    },
    {
      label: 'Nợ quá hạn',
      value: ins ? ins.missed_total : '—',
      sub: 'lượt bài hết hạn chưa làm',
      tone: ins && ins.missed_total > 0 ? 'low' : '',
    },
    {label: 'Bài kiểm tra', value: o.exams.total, sub: `${o.exams.open} đang mở · ${o.exams.closed} hết hạn`},
  ]

  return (
    <div className="dash">
      <KpiStrip items={kpis} />

      <div className="dash-row r-wide">
        <section className="dash-card">
          <header>
            <h3>Lượt nộp bài theo ngày</h3>
            <p>14 ngày gần nhất</p>
          </header>
          <DailyChart data={o.daily} />
        </section>
        <section className="dash-card">
          <header>
            <h3>Phân bố điểm</h3>
            <p>Số lượt nộp theo mức điểm</p>
          </header>
          <ScoreBars data={o.distribution} />
        </section>
      </div>

      <div className="dash-row r-even">
        <section className="dash-card">
          <header>
            <h3>Theo từng bài kiểm tra</h3>
            <p>Tỷ lệ học sinh đã nộp và điểm trung bình</p>
          </header>
          <ExamBars rows={o.exams_brief} />
        </section>
        <section className="dash-card">
          <header>
            <h3>Cần chú ý</h3>
            <p>Những việc nên xử lý trước</p>
          </header>
          {insErr ? (
            <p className="dash-empty static">Chưa tải được: {insErr}</p>
          ) : ins ? (
            <Attention d={ins} />
          ) : (
            <p className="dash-empty static">Đang tải…</p>
          )}
        </section>
      </div>

      <div className="dash-row r-even">
        <section className="dash-card">
          <header>
            <h3>Xếp hạng học sinh</h3>
            <p>Theo điểm trung bình</p>
          </header>
          <Ranking top={o.top} low={o.struggling} />
        </section>
        <section className="dash-card">
          <header>
            <h3>Nộp bài gần đây</h3>
            <p>5 lượt mới nhất</p>
          </header>
          {o.recent.length === 0 ? (
            <p className="dash-empty static">Chưa có lượt nộp bài nào.</p>
          ) : (
            <table className="dash-table">
              <thead>
                <tr>
                  <th>Học sinh</th>
                  <th>Bài</th>
                  <th className="r">Điểm</th>
                  <th className="r">Lúc</th>
                </tr>
              </thead>
              <tbody>
                {o.recent.slice(0, 5).map((r, i) => (
                  <tr key={i}>
                    <td>{r.student}</td>
                    <td className="clip" title={r.exam}>
                      {r.exam}
                    </td>
                    <td className={'r ' + tone(r.percent)}>{r.percent}%</td>
                    <td className="r">{fmtDT(r.date)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      </div>
    </div>
  )
}
