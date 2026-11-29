import type {HistBucket} from '@/lib/types'

export function Histogram({data, unit = ''}: {data: HistBucket[]; unit?: string}) {
  const max = Math.max(1, ...data.map(d => d.count))
  return (
    <div className="hist" role="img" aria-label="Biểu đồ phân bố">
      {data.map(d => (
        <div className="hist-col" key={d.label} title={`${d.label}${unit}: ${d.count}`}>
          <span className="hist-n">{d.count || ''}</span>
          <div className="hist-bar">
            <i
              className={d.low ? 'low' : d.high ? 'high' : ''}
              style={{height: `${(d.count / max) * 100}%`}}
            />
          </div>
          <small>{d.label}</small>
        </div>
      ))}
    </div>
  )
}

export function Heatmap({data}: {data: {date: string; count: number}[]}) {
  const max = Math.max(1, ...data.map(d => d.count))
  return (
    <div className="heat" role="img" aria-label="Hoạt động học tập 12 tuần gần đây">
      {data.map(d => (
        <i
          key={d.date}
          className={d.count ? 'on' : ''}
          title={`${d.date.slice(8)}/${d.date.slice(5, 7)}: ${d.count} lượt nộp bài`}
          style={d.count ? {opacity: 0.35 + (0.65 * d.count) / max} : undefined}
        />
      ))}
    </div>
  )
}

export function Trend({data}: {data: {title: string; percent: number; date: string}[]}) {
  if (data.length < 2) return <p className="ad-sub">Cần ít nhất 2 bài đã làm để vẽ xu hướng điểm.</p>
  const W = 520,
    H = 150,
    P = 20
  const y = (p: number) => H - P - (p / 100) * (H - 2 * P)
  const pts = data.map((d, i) => [P + (i * (W - 2 * P)) / (data.length - 1), y(d.percent)] as const)
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="trend" role="img" aria-label="Xu hướng điểm qua các bài">
      <line x1={P} x2={W - P} y1={y(50)} y2={y(50)} style={{stroke: 'var(--line)', strokeDasharray: '4 4'}} />
      <polyline
        points={pts.map(p => p.join(',')).join(' ')}
        style={{fill: 'none', stroke: 'var(--rose)', strokeWidth: 2}}
      />
      {pts.map(([x, yy], i) => (
        <circle key={i} cx={x} cy={yy} r={4} style={{fill: 'var(--rose)'}}>
          <title>
            {data[i].title}: {data[i].percent}%
          </title>
        </circle>
      ))}
    </svg>
  )
}
