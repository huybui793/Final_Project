'use client'
import {useMemo} from 'react'
import {MAP_LAND} from '@/lib/data/vietnam-map'

export type MapPoint = {id: string; title: string; lat: number; lon: number; color: string}
export const MAP_VIEWS = {
  all: {name: 'Cả nước', lon: [102, 110.4], lat: [8.3, 23.6]},
  delta: {name: 'Châu thổ sông Hồng', lon: [105.1, 107.0], lat: [19.8, 21.5]},
} as const
export type MapView = keyof typeof MAP_VIEWS
const K = Math.cos((16 * Math.PI) / 180),
  S = 60

export function PlaceMap({
  points,
  view,
  selected,
  hover,
  onSelect,
  onHover,
}: {
  points: MapPoint[]
  view: MapView
  selected?: string
  hover?: string
  onSelect: (id: string) => void
  onHover: (id?: string) => void
}) {
  const v = MAP_VIEWS[view]
  const W = (v.lon[1] - v.lon[0]) * K * S,
    H = (v.lat[1] - v.lat[0]) * S
  const px = (lon: number) => (lon - v.lon[0]) * K * S,
    py = (lat: number) => (v.lat[1] - lat) * S
  const land = useMemo(
    () =>
      MAP_LAND.map(c => ({
        id: c.id,
        vn: c.vn,
        d: c.rings
          .map(r => 'M' + r.map(([x, y]) => px(x).toFixed(1) + ' ' + py(y).toFixed(1)).join('L') + 'Z')
          .join(''),
      })),
    [view],
  ) // eslint-disable-line react-hooks/exhaustive-deps
  // Các điểm quá gần nhau được xếp thành vòng nhỏ để vẫn bấm được từng điểm.
  const placed = useMemo(() => {
    const base = points
      .filter(p => p.lat >= v.lat[0] && p.lat <= v.lat[1] && p.lon >= v.lon[0] && p.lon <= v.lon[1])
      .map(p => ({...p, x: px(p.lon), y: py(p.lat), ox: px(p.lon), oy: py(p.lat), grouped: false}))
    const thr = W * 0.03,
      rad = W * 0.034,
      seen = new Set<string>()
    for (const a of base) {
      if (seen.has(a.id)) continue
      const g = base.filter(b => !seen.has(b.id) && Math.hypot(b.ox - a.ox, b.oy - a.oy) < thr)
      g.forEach(b => seen.add(b.id))
      if (g.length > 1) {
        const cx = g.reduce((s, b) => s + b.ox, 0) / g.length,
          cy = g.reduce((s, b) => s + b.oy, 0) / g.length
        g.forEach((b, i) => {
          const t = (2 * Math.PI * i) / g.length - Math.PI / 2
          b.x = cx + rad * Math.cos(t)
          b.y = cy + rad * Math.sin(t)
          b.ox = cx
          b.oy = cy
          b.grouped = true
        })
      }
    }
    return base
  }, [points, view]) // eslint-disable-line react-hooks/exhaustive-deps
  const r = W * 0.0125,
    active = hover || selected,
    tip = placed.find(p => p.id === active)
  return (
    <div
      className="pm"
      style={{aspectRatio: `${W} / ${H}`, width: `min(100%, calc((100vh - 190px) * ${(W / H).toFixed(3)}))`}}
    >
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Bản đồ địa danh lịch sử">
        {land.map(c => (
          <path key={c.id} d={c.d} className={c.vn ? 'vn' : 'nb'} />
        ))}
        {view === 'all' && (
          <g className="isl" fontSize={W * 0.028}>
            <text x={W - 4} y={py(16.5)} textAnchor="end">
              Hoàng Sa ›
            </text>
            <text x={W - 4} y={py(9.6)} textAnchor="end">
              Trường Sa ›
            </text>
          </g>
        )}
        {placed
          .filter(p => p.grouped)
          .map(p => (
            <line key={'l' + p.id} x1={p.ox} y1={p.oy} x2={p.x} y2={p.y} className="lead" />
          ))}
        {placed.map(p => (
          <g
            key={p.id}
            className={'mk' + (p.id === active ? ' on' : '')}
            onMouseEnter={() => onHover(p.id)}
            onMouseLeave={() => onHover(undefined)}
            onClick={() => onSelect(p.id)}
            tabIndex={0}
            role="button"
            aria-label={p.title}
            onFocus={() => onHover(p.id)}
            onBlur={() => onHover(undefined)}
            onKeyDown={e => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault()
                onSelect(p.id)
              }
            }}
          >
            <circle cx={p.x} cy={p.y} r={r * 2.2} className="hit" />
            <circle cx={p.x} cy={p.y} r={r} fill={p.color} className="dot" />
          </g>
        ))}
      </svg>
      {tip && (
        <div className="tip" style={{left: `${(tip.x / W) * 100}%`, top: `${(tip.y / H) * 100}%`}}>
          {tip.title}
        </div>
      )}
    </div>
  )
}
