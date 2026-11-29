'use client'
import {useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties} from 'react'
import Link from 'next/link'
import {
  Search,
  X,
  ArrowUpRight,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  ExternalLink,
} from 'lucide-react'
import {CATS, PERIODS, EVENTS, catOf, periodOf, dateLabel} from '@/lib/data/timeline-data'
import type {TLEvent} from '@/lib/data/timeline-data'
import './timeline.css'

const fold = (s: string) => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/đ/g, 'd')

type Intro = {title: string; url: string; text: string}
const introCache = new Map<string, Intro | null>()
const stop = new Set([
  'cua',
  'va',
  'la',
  'o',
  'tai',
  'the',
  'nam',
  'cac',
  'mot',
  'tu',
  'den',
  'khoi',
  'nghia',
  'tran',
  'nha',
])
const toks = (t: string) =>
  fold(t)
    .split(/[^a-z0-9]+/)
    .filter(w => w.length > 1 && !stop.has(w))
// Giới thiệu lấy từ Wikipedia tiếng Việt (CC BY-SA 4.0). Chỉ nhận bài có tiêu đề trùng ý với mục để tránh hiện nhầm.
function useIntro(e: TLEvent | undefined) {
  const [st, setSt] = useState<{id: string; data: Intro | null; loading: boolean}>({
    id: '',
    data: null,
    loading: false,
  })
  useEffect(() => {
    if (!e) return
    const id = e.id
    if (introCache.has(id)) {
      setSt({id, data: introCache.get(id) || null, loading: false})
      return
    }
    setSt({id, data: null, loading: true})
    const ac = new AbortController()
    const q = encodeURIComponent(e.title.replace(/\(.*?\)/g, '').trim())
    fetch(
      `https://vi.wikipedia.org/w/api.php?action=query&generator=search&gsrsearch=${q}&gsrlimit=4&prop=extracts%7Cinfo&exintro=1&explaintext=1&exlimit=4&inprop=url&format=json&formatversion=2&origin=*`,
      {signal: ac.signal},
    )
      .then(r => r.json())
      .then(j => {
        const pages: {title: string; fullurl: string; extract?: string; index: number}[] = (
          j?.query?.pages || []
        )
          .slice()
          .sort((a: {index: number}, b: {index: number}) => a.index - b.index)
        const want = toks(e.title)
        const hit = pages.find(pg => {
          if (!pg.extract || pg.extract.length < 80) return false
          const have = new Set(toks(pg.title))
          const common = want.filter(w => have.has(w)).length
          return want.length > 0 && common / want.length >= 0.6
        })
        const data = hit
          ? {
              title: hit.title,
              url: hit.fullurl,
              text: hit.extract!.trim().split(/\n+/).slice(0, 3).join('\n'),
            }
          : null
        introCache.set(id, data)
        setSt({id, data, loading: false})
      })
      .catch(err => {
        if (err?.name !== 'AbortError') {
          introCache.set(id, null)
          setSt({id, data: null, loading: false})
        }
      })
    return () => ac.abort()
  }, [e?.id]) // eslint-disable-line react-hooks/exhaustive-deps
  return e && st.id === e.id ? st : {id: '', data: null, loading: !!e}
}
/** Chọn chữ sáng hoặc tối, cái nào tương phản hơn với nền màu `hex`. */
function onColor(hex: string) {
  const [r, g, b] = [1, 3, 5]
    .map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map(v => (v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)))
  const L = 0.2126 * r + 0.7152 * g + 0.0722 * b
  return (L + 0.05) / 0.05 > 1.05 / (L + 0.05) ? '#26231e' : '#fff'
}
const GAP = 22 // khoảng cách giữa các dải
const RIB = 14 // độ dày dải

// Mỗi giai đoạn (có end) là một "nhánh" tách khỏi trục tại dòng bắt đầu và nhập lại trục tại dòng cuối
// còn nằm trong giai đoạn. Các nhánh chồng nhau được xếp vào các làn khác nhau.
type Span = {i: number; last: number; lane: number; color: string; label: string}
function layout(rows: TLEvent[]) {
  const spans: Span[] = []
  const ends: number[] = []
  rows.forEach((e, i) => {
    if (e.end == null) return
    let last = i
    for (let j = i + 1; j < rows.length && rows[j].year <= e.end; j++) last = j
    let lane = ends.findIndex(x => x < i)
    if (lane < 0) lane = ends.length
    ends[lane] = last
    spans.push({i, last, lane, color: catOf(e.cat).color, label: e.title + ' · ' + dateLabel(e)})
  })
  return {spans, count: ends.length}
}

type Geo = {ys: number[]; bottoms: number[]; ax: number; h: number}

const SAVED_KEY = 'sv-tl-last'
const readSaved = () => {
  try {
    return localStorage.getItem(SAVED_KEY) || ''
  } catch {
    return ''
  }
}
const writeSaved = (id: string) => {
  try {
    localStorage.setItem(SAVED_KEY, id)
  } catch {
    /* trình duyệt chặn lưu trữ: bỏ qua */
  }
}
/** "938", "-179", "179 TCN" -> số năm (TCN là năm âm). */
function parseYear(raw: string): number | null {
  const m = raw.trim().match(/^(-?\d{1,4})\s*(tcn)?$/i)
  if (!m) return null
  const n = parseInt(m[1], 10)
  return m[2] ? -Math.abs(n) : n
}

const HELP: [string, string][] = [
  [
    'Cuộn để đi qua thời gian',
    'Mỗi mốc nằm trên trục giữa theo thứ tự năm. Cột bên trái cho biết bạn đang ở thời kỳ nào.',
  ],
  [
    'Dải màu là các giai đoạn',
    'Một giai đoạn kéo dài nhiều năm (một triều đại, một phong trào) tách khỏi trục và nhập lại khi kết thúc. Các giai đoạn trùng nhau chạy song song.',
  ],
  [
    'Lọc và tìm',
    'Dùng ô tìm kiếm, thời kỳ, nhóm màu hoặc khoảng năm. Chế độ "Nổi bật" chỉ giữ các mốc quan trọng nhất.',
  ],
  [
    'Nhảy tới một năm',
    'Gõ năm vào ô "Đi đến năm…" (ví dụ 938, hoặc 179 TCN). Nút "Tiếp tục từ…" đưa bạn về chỗ đã xem lần trước.',
  ],
]

export function Timeline({initialId, initialPeriod}: {initialId?: string; initialPeriod?: string}) {
  const startPeriod =
    PERIODS.find(
      p =>
        fold(p.title) === fold(initialPeriod || '#') ||
        p.keys.some(k => fold(k) === fold(initialPeriod || '#')),
    )?.id || ''
  const [q, setQ] = useState(''),
    [period, setPeriod] = useState(startPeriod),
    [cat, setCat] = useState('')
  const [mode, setMode] = useState<'detail' | 'featured'>('detail'),
    [lanes, setLanes] = useState(true)
  const [from, setFrom] = useState(''),
    [to, setTo] = useState('')
  const [sel, setSel] = useState<string | undefined>(
    EVENTS.some(e => e.id === initialId) ? initialId : undefined,
  )
  const [activeId, setActiveId] = useState<string>()
  const [pop, setPop] = useState<'help' | 'about' | null>(null)
  const [goto, setGoto] = useState(''),
    [gotoErr, setGotoErr] = useState('')
  const [saved, setSaved] = useState('')
  const [flash, setFlash] = useState<string>()

  const rows = useMemo(
    () =>
      EVENTS.filter(
        e =>
          (!period || e.period === period) &&
          (!cat || e.cat === cat) &&
          (mode === 'detail' || e.featured) &&
          (from === '' || e.year >= +from) &&
          (to === '' || e.year <= +to) &&
          (!q || fold(e.title + ' ' + e.summary).includes(fold(q))),
      ),
    [q, period, cat, mode, from, to],
  )
  const lay = useMemo(() => layout(rows), [rows])
  const laneW = lanes && lay.count ? lay.count * GAP + 8 : 0
  const listRef = useRef<HTMLOListElement>(null)
  const [geo, setGeo] = useState<Geo>({ys: [], bottoms: [], ax: 0, h: 0})
  const measure = useCallback(() => {
    const ol = listRef.current
    if (!ol) return
    const o = ol.getBoundingClientRect()
    const ys: number[] = [],
      bottoms: number[] = []
    let ax = 0
    Array.from(ol.children).forEach(li => {
      const pill = li.querySelector('.tl-pill')!.getBoundingClientRect()
      const axis = li.querySelector('.tl-axis')!.getBoundingClientRect()
      ys.push(pill.top + pill.height / 2 - o.top)
      bottoms.push(li.getBoundingClientRect().bottom - o.top)
      ax = axis.left + axis.width / 2 - o.left
    })
    setGeo({ys, bottoms, ax, h: o.height})
  }, [])
  useLayoutEffect(() => {
    measure()
  }, [rows, mode, lanes, measure])
  useEffect(() => {
    const ol = listRef.current
    if (!ol) return
    const ro = new ResizeObserver(measure)
    ro.observe(ol)
    return () => ro.disconnect()
  }, [measure])

  // Mốc đang ở gần đầu màn hình = "bạn đang ở đây" (thay cho việc phải rê chuột).
  useEffect(() => {
    const ol = listRef.current
    if (!ol || typeof IntersectionObserver === 'undefined') return
    const io = new IntersectionObserver(
      es => {
        const hit = es
          .filter(e => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0]
        const id = (hit?.target as HTMLElement | undefined)?.dataset.id
        if (id) setActiveId(id)
      },
      {rootMargin: '-25% 0px -60% 0px'},
    )
    Array.from(ol.children).forEach(li => io.observe(li))
    return () => io.disconnect()
  }, [rows])
  useEffect(() => {
    setSaved(readSaved())
  }, [])
  const active = rows.find(r => r.id === activeId) || rows[0]
  useEffect(() => {
    if (activeId && rows.some(r => r.id === activeId)) {
      const t = setTimeout(() => writeSaved(activeId), 600)
      return () => clearTimeout(t)
    }
  }, [activeId, rows])

  const chosen = EVENTS.find(e => e.id === sel)
  const intro = useIntro(chosen)
  const chosenIdx = rows.findIndex(r => r.id === sel)
  const near = active
    ? EVENTS.filter(e => e.id !== active.id)
        .sort((a, b) => Math.abs(a.year - active.year) - Math.abs(b.year - active.year))
        .slice(0, 3)
        .sort((a, b) => a.year - b.year)
    : []
  const savedEv = saved && saved !== active?.id ? rows.find(r => r.id === saved) : undefined

  const jumpTo = useCallback(
    (id: string) => {
      const idx = rows.findIndex(r => r.id === id)
      const li = idx >= 0 ? (listRef.current?.children[idx] as HTMLElement | undefined) : undefined
      if (!li) return
      li.scrollIntoView({behavior: 'smooth', block: 'center'})
      setFlash(id)
      setTimeout(() => setFlash(undefined), 1600)
    },
    [rows],
  )
  function submitGoto(e: React.FormEvent) {
    e.preventDefault()
    const y = parseYear(goto)
    if (y === null) {
      setGotoErr('Nhập năm, ví dụ 938 hoặc 179 TCN.')
      return
    }
    if (!rows.length) {
      setGotoErr('Không có mốc nào trong bộ lọc hiện tại.')
      return
    }
    setGotoErr('')
    const best = rows.reduce((a, b) => (Math.abs(b.year - y) < Math.abs(a.year - y) ? b : a))
    jumpTo(best.id)
  }

  useEffect(() => {
    if (!sel && !pop) return
    const k = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setSel(undefined)
        setPop(null)
      }
    }
    addEventListener('keydown', k)
    return () => removeEventListener('keydown', k)
  }, [sel, pop])
  const clear = () => {
    setQ('')
    setPeriod('')
    setCat('')
    setFrom('')
    setTo('')
  }
  const counts = useMemo(
    () => ({events: rows.filter(r => r.end == null).length, spans: rows.filter(r => r.end != null).length}),
    [rows],
  )
  const catCount = (id: string) => EVENTS.filter(e => e.cat === id).length

  return (
    <div className="tl">
      <div className="tl-top">
        <div>
          <div className="eyebrow">
            <span className="rule" />
            Những dòng chảy đan xen
          </div>
          <h1>Dòng thời gian</h1>
          <p>Theo dấu sự kiện, con người và những thay đổi làm nên Việt Nam.</p>
        </div>
        <button className="tl-help" onClick={() => setPop('help')}>
          <CircleHelp size={15} />
          Cách khám phá
        </button>
      </div>
      <div className="tl-bar">
        <label className="search-field">
          <Search size={16} />
          <input
            placeholder="Tìm trong dòng thời gian…"
            aria-label="Tìm trong dòng thời gian"
            value={q}
            onChange={e => setQ(e.target.value)}
          />
        </label>
        <label className="tl-sel">
          Thời kỳ
          <select value={period} onChange={e => setPeriod(e.target.value)}>
            <option value="">Tất cả thời kỳ</option>
            {PERIODS.map(p => (
              <option key={p.id} value={p.id}>
                {p.title}
              </option>
            ))}
          </select>
        </label>
        <div className="tl-seg" role="group" aria-label="Chế độ hiển thị">
          <button className={mode === 'featured' ? 'on' : ''} onClick={() => setMode('featured')}>
            Nổi bật
          </button>
          <button className={mode === 'detail' ? 'on' : ''} onClick={() => setMode('detail')}>
            Chi tiết
          </button>
        </div>
        <label>
          <input type="checkbox" checked={lanes} onChange={e => setLanes(e.target.checked)} />
          Dải thời gian
        </label>
      </div>
      <details className="tl-range">
        <summary>Chọn khoảng năm</summary>
        <div>
          Từ <input type="number" placeholder="-2000" value={from} onChange={e => setFrom(e.target.value)} />{' '}
          đến <input type="number" placeholder="2007" value={to} onChange={e => setTo(e.target.value)} />
          <small>Số âm = TCN</small>
        </div>
      </details>
      <div className="tl-chips">
        <button className={!cat ? 'on' : ''} onClick={() => setCat('')}>
          <i />
          Tất cả
        </button>
        {CATS.map(c => (
          <button
            key={c.id}
            className={cat === c.id ? 'on' : ''}
            style={{'--c': c.color} as CSSProperties}
            onClick={() => setCat(cat === c.id ? '' : c.id)}
          >
            <i />
            {c.label}
            <em>{catCount(c.id)}</em>
          </button>
        ))}
      </div>
      <p className="tl-count" aria-live="polite">
        <b>{rows.length}</b> mục · {counts.events} sự kiện · {counts.spans} giai đoạn
      </p>

      <div className="tl-body">
        <div className="tl-left">
          <nav className="tl-rail" aria-label="Đi qua thời gian">
            <small>Đi qua thời gian</small>
            <button className={!period ? 'on' : ''} onClick={() => setPeriod('')}>
              Toàn bộ dòng chảy<span>Từ cổ đại đến hôm nay</span>
            </button>
            {PERIODS.map(p => (
              <button key={p.id} className={period === p.id ? 'on' : ''} onClick={() => setPeriod(p.id)}>
                {p.title}
                <span>{p.range}</span>
              </button>
            ))}
          </nav>
          {active && (
            <div className="tl-here">
              <small>Bạn đang ở</small>
              <div className="big">{dateLabel(active)}</div>
              <form onSubmit={submitGoto}>
                <input
                  value={goto}
                  onChange={e => {
                    setGoto(e.target.value)
                    setGotoErr('')
                  }}
                  placeholder="Đi đến năm…"
                  aria-label="Đi đến năm"
                  inputMode="text"
                />
                <button aria-label="Đi">
                  <ArrowRight size={16} />
                </button>
              </form>
              {gotoErr && (
                <p className="err" role="alert">
                  {gotoErr}
                </p>
              )}
              {savedEv && (
                <button className="resume" onClick={() => jumpTo(savedEv.id)}>
                  Tiếp tục từ {dateLabel(savedEv)} <ArrowRight size={13} />
                </button>
              )}
            </div>
          )}
        </div>

        <div>
          <div className="tl-wrap">
            {lanes && geo.h > 0 && (
              <svg className="tl-svg" width="100%" height={geo.h} aria-hidden>
                {lay.spans.map(sp => {
                  const y0 = geo.ys[sp.i],
                    y1 = sp.last > sp.i ? geo.ys[sp.last] : geo.bottoms[sp.i] - 12
                  if (y0 == null || y1 == null || y1 - y0 < 24) return null
                  const lx = laneW - RIB - GAP * sp.lane,
                    ax = geo.ax,
                    r = Math.min(64, (y1 - y0) / 2)
                  const d = `M${ax},${y0} C${ax},${y0 + r * 0.75} ${lx},${y0 + r * 0.25} ${lx},${y0 + r} L${lx},${y1 - r} C${lx},${y1 - r * 0.25} ${ax},${y1 - r * 0.75} ${ax},${y1}`
                  const room = y1 - y0 - 2 * r,
                    chars = Math.floor((room - 12) / 6.2)
                  return (
                    <g key={sp.i}>
                      <path
                        d={d}
                        fill="none"
                        stroke={sp.color}
                        strokeWidth={RIB}
                        strokeLinecap="round"
                        opacity=".92"
                      />
                      {chars >= 8 && (
                        <text
                          transform={`translate(${lx} ${(y0 + y1) / 2}) rotate(-90)`}
                          textAnchor="middle"
                          dominantBaseline="central"
                          fill={onColor(sp.color)}
                          fontSize="10"
                          fontWeight="700"
                          style={{letterSpacing: '.02em'}}
                        >
                          {sp.label.length > chars ? sp.label.slice(0, chars - 1) + '…' : sp.label}
                        </text>
                      )}
                    </g>
                  )
                })}
              </svg>
            )}
            <ol className="tl-list" ref={listRef} style={{'--lw': laneW + 'px'} as CSSProperties}>
              {rows.map((e, i) => {
                const c = catOf(e.cat),
                  p = periodOf(e.year),
                  np = i === 0 || periodOf(rows[i - 1].year).id !== p.id
                return (
                  <li
                    key={e.id}
                    data-id={e.id}
                    className={'tl-row' + (np ? ' np' : '') + (flash === e.id ? ' flash' : '')}
                    onFocus={() => setActiveId(e.id)}
                  >
                    <div className="tl-axis">
                      <span className="tl-pill" style={{background: c.color, color: onColor(c.color)}}>
                        {dateLabel(e)}
                      </span>
                    </div>
                    <div className="tl-main">
                      {np && (
                        <h2 className="tl-period">
                          {p.title}
                          <small>{p.range}</small>
                        </h2>
                      )}
                      <button
                        className={'tl-card' + (e.end != null ? ' span' : '')}
                        style={{'--c': c.color} as CSSProperties}
                        onClick={() => setSel(e.id)}
                      >
                        <small className="meta">
                          <span>{dateLabel(e)}</span>
                          <b>{c.label}</b>
                          {e.end != null && <u>Giai đoạn</u>}
                        </small>
                        <h3>{e.title}</h3>
                        {mode === 'detail' && <p>{e.summary}</p>}
                        {mode === 'detail' && (
                          <span className="tags">
                            <span>
                              <i />
                              {c.label}
                            </span>
                            <span>{e.note ? 'Có ghi chú niên đại' : 'Tư liệu biên soạn'}</span>
                          </span>
                        )}
                        <ArrowUpRight size={16} />
                      </button>
                    </div>
                  </li>
                )
              })}
            </ol>
          </div>
          {!rows.length && (
            <div className="empty">
              Chưa có sự kiện phù hợp với bộ lọc này.
              <button className="btn" onClick={clear}>
                Xóa bộ lọc
              </button>
            </div>
          )}
        </div>

        <aside className="tl-side">
          {active && (
            <div className="tl-box">
              <small>Cùng thời điểm</small>
              <div className="big">{dateLabel(active)}</div>
              <h4>Thời kỳ</h4>
              <div>{periodOf(active.year).title}</div>
              <h4>Sự kiện lân cận</h4>
              {near.map(n => (
                <button key={n.id} onClick={() => setSel(n.id)}>
                  <span>{dateLabel(n)}</span>
                  {n.title}
                </button>
              ))}
              <Link className="tl-ask" href="/ai">
                Hỏi trợ lý AI về giai đoạn này →
              </Link>
            </div>
          )}
          <div className="tl-note">
            <ArrowUpRight size={18} />
            <h3>Mỗi câu chuyện, một điểm tựa.</h3>
            <p>Đọc nguồn tham khảo, niên đại và xuất xứ hình ảnh trong từng mục.</p>
            <button onClick={() => setPop('about')}>
              Về dữ liệu &amp; phương pháp <ArrowRight size={12} />
            </button>
          </div>
        </aside>
      </div>

      {pop && (
        <>
          <div className="tl-dim" onClick={() => setPop(null)} />
          <div
            className="tl-modal"
            role="dialog"
            aria-modal="true"
            aria-label={pop === 'help' ? 'Cách khám phá' : 'Về dữ liệu và phương pháp'}
          >
            <header>
              <h2>{pop === 'help' ? 'Cách khám phá' : 'Về dữ liệu & phương pháp'}</h2>
              <button className="x" aria-label="Đóng" onClick={() => setPop(null)}>
                <X size={16} />
              </button>
            </header>
            {pop === 'help' ? (
              <ol>
                {HELP.map(([t, d]) => (
                  <li key={t}>
                    <b>{t}</b>
                    <p>{d}</p>
                  </li>
                ))}
              </ol>
            ) : (
              <div className="body">
                <p>
                  Các mục được biên soạn cho mục đích học tập, dựa trên giáo trình và tư liệu phổ biến. Niên
                  đại cổ và các mốc dựa trên truyền thuyết hoặc khảo cổ học mang tính ước chừng; những mục như
                  vậy có nhãn "Có ghi chú niên đại".
                </p>
                <p>
                  Phần bổ sung (khoảng 190 mục) được biên soạn lại bằng tiếng Việt từ niên biểu “Timeline of
                  Vietnamese history” trên Wikipedia (giấy phép CC BY-SA 4.0). Tiêu đề và tóm tắt đã được diễn
                  đạt lại và có thể chưa trùng khớp từng chữ với bản gốc.
                </p>
                <p>
                  Năm trước Công nguyên (TCN) được hiển thị là số âm khi lọc theo khoảng năm. Đây không phải
                  nguồn tra cứu học thuật gốc: hãy đối chiếu với sách giáo khoa hoặc tài liệu của giáo viên
                  khi làm bài.
                </p>
              </div>
            )}
          </div>
        </>
      )}

      {chosen && (
        <>
          <div className="tl-dim" onClick={() => setSel(undefined)} />
          <aside className="tl-drawer" role="dialog" aria-modal="true" aria-label={chosen.title}>
            <header>
              <small>Sự kiện</small>
              <span className="acts">
                {chosenIdx > 0 && (
                  <button className="x" aria-label="Mục trước" onClick={() => setSel(rows[chosenIdx - 1].id)}>
                    <ChevronLeft size={16} />
                  </button>
                )}
                {chosenIdx >= 0 && chosenIdx < rows.length - 1 && (
                  <button className="x" aria-label="Mục sau" onClick={() => setSel(rows[chosenIdx + 1].id)}>
                    <ChevronRight size={16} />
                  </button>
                )}
                <Link className="x" aria-label="Mở trang riêng" href={`/timeline?id=${chosen.id}`}>
                  <ExternalLink size={15} />
                </Link>
                <button className="x" aria-label="Đóng" onClick={() => setSel(undefined)}>
                  <X size={16} />
                </button>
              </span>
            </header>
            <small
              className="kick"
              style={{color: `color-mix(in srgb,${catOf(chosen.cat).color} 62%,var(--ink))`}}
            >
              {dateLabel(chosen)}
            </small>
            <h2>{chosen.title}</h2>
            <p className="lead">{chosen.summary}</p>
            <span className="chip" style={{'--c': catOf(chosen.cat).color} as CSSProperties}>
              <i />
              {catOf(chosen.cat).label}
            </span>
            <section className="tl-intro">
              <h3>Giới thiệu</h3>
              {intro.loading ? (
                <p className="muted">Đang tải phần giới thiệu…</p>
              ) : intro.data ? (
                <>
                  <div className="txt">
                    {intro.data.text.split('\n').map((l, i) => (
                      <p key={i}>{l}</p>
                    ))}
                  </div>
                  <p className="src">
                    Nguồn:{' '}
                    <a href={intro.data.url} target="_blank" rel="noreferrer">
                      {intro.data.title}
                    </a>{' '}
                    · Wikipedia tiếng Việt · CC BY-SA 4.0. Nội dung được lấy tự động theo tên mục; hãy đối
                    chiếu với giáo trình.
                  </p>
                </>
              ) : (
                <p className="muted">
                  Chưa có bài giới thiệu chi tiết cho mục này. Bạn có thể hỏi trợ lý AI để được giải thích dựa
                  trên tài liệu đã nạp.
                </p>
              )}
            </section>
            <dl className="tl-facts">
              <dt>Niên đại</dt>
              <dd>{dateLabel(chosen)}</dd>
              <dt>Thời kỳ</dt>
              <dd>
                {periodOf(chosen.year).title} <small>({periodOf(chosen.year).range})</small>
              </dd>
              <dt>Thể loại</dt>
              <dd>{catOf(chosen.cat).label}</dd>
              <dt>Loại mục</dt>
              <dd>
                {chosen.end != null ? 'Giai đoạn' : 'Sự kiện'}
                {chosen.featured ? ' · Nổi bật' : ''}
              </dd>
              {chosen.note && (
                <>
                  <dt>Ghi chú</dt>
                  <dd>{chosen.note}</dd>
                </>
              )}
            </dl>
            <Link className="btn primary" href="/ai">
              Hỏi trợ lý AI
            </Link>
          </aside>
        </>
      )}
    </div>
  )
}
