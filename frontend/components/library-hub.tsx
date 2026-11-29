'use client'
import {useEffect, useMemo, useState, type CSSProperties} from 'react'
import Link from 'next/link'
import {Search, X, ArrowRight, ChevronLeft, ChevronRight} from 'lucide-react'
import {EVENTS, PERIODS, periodOf, dateLabel, yearLabel} from '@/lib/data/timeline-data'
import {PEOPLE, PLACES, STORIES, PEOPLE_GROUPS, PLACE_KINDS, PLACE_GEO} from '@/lib/data/library-hub-data'
import {PlaceMap, MAP_VIEWS, type MapView} from './place-map'
import {Collection} from './collection'
import type {Entry, Period} from '@/lib/types'
import './timeline.css'
import './library-hub.css'

type Tab = 'people' | 'places' | 'stories' | 'collection'
const TABS: [Tab, string][] = [
  ['people', 'Nhân vật'],
  ['places', 'Địa danh'],
  ['stories', 'Câu chuyện'],
  ['collection', 'Bộ sưu tập'],
]
const fold = (s: string) => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/đ/g, 'd')
// Màu dịu theo nhóm, cùng tông với dòng thời gian.
const COLOR: Record<string, string> = {
  'Vua & triều đại': '#c9a06a',
  'Tướng lĩnh & khởi nghĩa': '#b4584f',
  'Văn hóa & tư tưởng': '#a07a94',
  'Cách mạng & chính trị': '#7c9885',
  'Kinh đô': '#c9a06a',
  'Chiến trường': '#b4584f',
  'Di tích': '#a07a94',
  'Thương cảng & đô thị': '#6f8ba3',
}
const initials = (n: string) =>
  n
    .replace(/\(.*?\)/g, '')
    .trim()
    .split(/\s+/)
    .slice(-2)
    .map(w => w[0])
    .join('')
    .toUpperCase()
const eventOf = (t: string) => EVENTS.find(e => e.title === t)

type Card = {
  id: string
  title: string
  meta: string
  tag: string
  summary: string
  related: string[]
  year: number
  kind: 'person' | 'place'
}
const PEOPLE_CARDS: Card[] = PEOPLE.map(([name, years, group, year, summary, related], i) => ({
  id: 'p' + i,
  title: name,
  meta: years,
  tag: group,
  summary,
  related,
  year,
  kind: 'person',
}))
const PLACE_CARDS: Card[] = PLACES.map(([name, region, kind, year, summary, related], i) => ({
  id: 'l' + i,
  title: name,
  meta: region,
  tag: kind,
  summary,
  related,
  year,
  kind: 'place',
}))

export function LibraryHub({
  items,
  periods,
  initialTab,
  initialId,
  initialPeriod,
}: {
  items: Entry[]
  periods: Period[]
  initialTab?: string
  initialId?: string
  initialPeriod?: string
}) {
  const guess: Tab =
    initialId?.[0] === 'r'
      ? 'collection'
      : initialId?.[0] === 'l'
        ? 'places'
        : initialId?.[0] === 's'
          ? 'stories'
          : TABS.some(t => t[0] === initialTab)
            ? (initialTab as Tab)
            : 'people'
  const [tab, setTab] = useState<Tab>(guess)
  const [q, setQ] = useState(''),
    [tag, setTag] = useState(''),
    [period, setPeriod] = useState('')
  const [view, setView] = useState<MapView>('all'),
    [hov, setHov] = useState<string>()
  const [sel, setSel] = useState<string | undefined>(
    initialId && initialId[0] !== 'r' ? initialId : undefined,
  )
  useEffect(() => {
    try {
      const u = new URL(location.href)
      u.searchParams.set('tab', tab)
      history.replaceState(null, '', u)
    } catch {}
  }, [tab])
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSel(undefined)
    }
    addEventListener('keydown', k)
    return () => removeEventListener('keydown', k)
  }, [])
  const switchTab = (t: Tab) => {
    setTab(t)
    setQ('')
    setTag('')
    setPeriod('')
    setSel(undefined)
  }

  const base = tab === 'people' ? PEOPLE_CARDS : tab === 'places' ? PLACE_CARDS : []
  const shown = useMemo(
    () =>
      base.filter(
        c =>
          (!tag || c.tag === tag) &&
          (!period || periodOf(c.year).id === period) &&
          fold(c.title + ' ' + c.summary + ' ' + c.tag).includes(fold(q)),
      ),
    [base, tag, period, q],
  )
  const stories = useMemo(
    () =>
      STORIES.map((s, i) => ({...s, id: 's' + i})).filter(s =>
        fold(s.title + ' ' + s.intro).includes(fold(q)),
      ),
    [q],
  )
  const points = useMemo(
    () =>
      shown
        .filter(c => c.kind === 'place' && PLACE_GEO[c.title])
        .map(c => ({
          id: c.id,
          title: c.title,
          lat: PLACE_GEO[c.title][0],
          lon: PLACE_GEO[c.title][1],
          color: COLOR[c.tag],
        })),
    [shown],
  )
  const chosen = [...PEOPLE_CARDS, ...PLACE_CARDS].find(c => c.id === sel)
  const story =
    stories.find(s => s.id === sel) || STORIES.map((s, i) => ({...s, id: 's' + i})).find(s => s.id === sel)
  const idx = chosen ? shown.findIndex(c => c.id === chosen.id) : -1
  const tags = tab === 'people' ? PEOPLE_GROUPS : PLACE_KINDS
  const count = (t: Tab) =>
    t === 'people'
      ? PEOPLE.length
      : t === 'places'
        ? PLACES.length
        : t === 'stories'
          ? STORIES.length
          : items.length

  return (
    <div className="lh">
      <div className="lh-tabs" role="tablist">
        {TABS.map(([id, label]) => (
          <button
            key={id}
            role="tab"
            aria-selected={tab === id}
            className={tab === id ? 'on' : ''}
            onClick={() => switchTab(id)}
          >
            {label}
            <em>{count(id)}</em>
          </button>
        ))}
      </div>

      {tab === 'collection' ? (
        <Collection
          isLibrary
          items={items}
          periods={periods}
          initialId={initialId?.[0] === 'r' ? initialId : undefined}
          initialPeriod={initialPeriod}
        />
      ) : (
        <>
          <div className="lh-bar">
            <label className="search-field">
              <Search size={16} />
              <input
                aria-label="Tìm kiếm"
                placeholder={
                  tab === 'people' ? 'Tìm nhân vật…' : tab === 'places' ? 'Tìm địa danh…' : 'Tìm câu chuyện…'
                }
                value={q}
                onChange={e => setQ(e.target.value)}
              />
            </label>
            {tab !== 'stories' && (
              <select aria-label="Lọc theo thời kỳ" value={period} onChange={e => setPeriod(e.target.value)}>
                <option value="">Tất cả thời kỳ</option>
                {PERIODS.filter(p => base.some(c => periodOf(c.year).id === p.id)).map(p => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </select>
            )}
          </div>
          {tab !== 'stories' && (
            <div className="lh-chips">
              <button className={!tag ? 'on' : ''} onClick={() => setTag('')}>
                Tất cả
              </button>
              {tags.map(t => (
                <button
                  key={t}
                  className={tag === t ? 'on' : ''}
                  style={{'--c': COLOR[t]} as CSSProperties}
                  onClick={() => setTag(tag === t ? '' : t)}
                >
                  <i />
                  {t}
                  <em>{base.filter(c => c.tag === t).length}</em>
                </button>
              ))}
            </div>
          )}
          <small className="lh-count" aria-live="polite">
            {tab === 'stories'
              ? stories.length + ' câu chuyện'
              : shown.length + (tab === 'people' ? ' nhân vật' : ' địa danh')}
          </small>

          {tab === 'stories' ? (
            <div className="lh-grid stories">
              {stories.map((s, i) => (
                <button key={s.id} className="lh-card story" onClick={() => setSel(s.id)}>
                  <small className="kick">
                    Câu chuyện {i + 1} · {s.kicker}
                  </small>
                  <h3>{s.title}</h3>
                  <p>{s.intro}</p>
                  <span className="foot">
                    {s.steps.length} bước <ArrowRight size={13} />
                  </span>
                </button>
              ))}
            </div>
          ) : (
            <div className={tab === 'places' ? 'lh-split' : undefined}>
              {tab === 'places' && (
                <aside className="lh-map">
                  <div className="lh-views">
                    {(Object.keys(MAP_VIEWS) as MapView[]).map(k => (
                      <button key={k} className={view === k ? 'on' : ''} onClick={() => setView(k)}>
                        {MAP_VIEWS[k].name}
                      </button>
                    ))}
                  </div>
                  <PlaceMap
                    points={points}
                    view={view}
                    selected={sel}
                    hover={hov}
                    onSelect={setSel}
                    onHover={setHov}
                  />
                  <p className="note">
                    Vị trí gần đúng. Các điểm sát nhau được tách ra để dễ bấm; chọn “Châu thổ sông Hồng” để
                    xem rõ hơn.
                  </p>
                </aside>
              )}
              <div className={'lh-grid' + (tab === 'places' ? ' two' : '')}>
                {shown.map(c => (
                  <button
                    key={c.id}
                    className={'lh-card' + (hov === c.id || sel === c.id ? ' hot' : '')}
                    style={{'--c': COLOR[c.tag]} as CSSProperties}
                    onMouseEnter={() => setHov(c.id)}
                    onMouseLeave={() => setHov(undefined)}
                    onClick={() => setSel(c.id)}
                  >
                    <span className="badge" aria-hidden>
                      {c.kind === 'person' ? initials(c.title) : c.title[0]}
                    </span>
                    <div>
                      <small className="kick">{c.meta}</small>
                      <h3>{c.title}</h3>
                      <p>{c.summary}</p>
                      <span className="foot">
                        <i />
                        {c.tag}
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
          {tab !== 'stories' && !shown.length && (
            <div className="empty">
              Chưa có kết quả phù hợp.
              <button
                className="btn"
                onClick={() => {
                  setQ('')
                  setTag('')
                  setPeriod('')
                }}
              >
                Xóa bộ lọc
              </button>
            </div>
          )}
        </>
      )}

      {(chosen || story) && (
        <>
          <div className="tl-dim" onClick={() => setSel(undefined)} />
          <aside className="tl-drawer" role="dialog" aria-modal="true" aria-label={(chosen || story)!.title}>
            <header>
              <small>{story ? 'Câu chuyện' : chosen!.kind === 'person' ? 'Nhân vật' : 'Địa danh'}</small>
              <span className="acts">
                {chosen && idx > 0 && (
                  <button className="x" aria-label="Mục trước" onClick={() => setSel(shown[idx - 1].id)}>
                    <ChevronLeft size={16} />
                  </button>
                )}
                {chosen && idx >= 0 && idx < shown.length - 1 && (
                  <button className="x" aria-label="Mục sau" onClick={() => setSel(shown[idx + 1].id)}>
                    <ChevronRight size={16} />
                  </button>
                )}
                <button className="x" aria-label="Đóng" onClick={() => setSel(undefined)}>
                  <X size={16} />
                </button>
              </span>
            </header>
            {chosen && (
              <>
                <small
                  className="kick"
                  style={{color: `color-mix(in srgb,${COLOR[chosen.tag]} 62%,var(--ink))`}}
                >
                  {chosen.meta}
                </small>
                <h2>{chosen.title}</h2>
                <p className="lead">{chosen.summary}</p>
                <span className="chip" style={{'--c': COLOR[chosen.tag]} as CSSProperties}>
                  <i />
                  {chosen.tag}
                </span>
                <dl className="tl-facts">
                  <dt>{chosen.kind === 'person' ? 'Sống' : 'Khu vực'}</dt>
                  <dd>{chosen.meta}</dd>
                  <dt>Thời kỳ</dt>
                  <dd>
                    {periodOf(chosen.year).title} <small>({periodOf(chosen.year).range})</small>
                  </dd>
                </dl>
                {chosen.related.length > 0 && (
                  <section className="lh-rel">
                    <h3>Sự kiện liên quan</h3>
                    {chosen.related
                      .map(eventOf)
                      .filter((e): e is NonNullable<ReturnType<typeof eventOf>> => !!e)
                      .map(e => (
                        <Link key={e.id} href={`/timeline?id=${e.id}`}>
                          <b>{dateLabel(e)}</b>
                          <span>{e.title}</span>
                          <ArrowRight size={13} />
                        </Link>
                      ))}
                  </section>
                )}
                <Link className="btn primary" href="/ai">
                  Hỏi trợ lý AI về {chosen.title}
                </Link>
              </>
            )}
            {story && (
              <>
                <small className="kick">{story.kicker}</small>
                <h2>{story.title}</h2>
                <p className="lead">{story.intro}</p>
                <ol className="lh-steps">
                  {story.steps
                    .map(eventOf)
                    .filter((e): e is NonNullable<ReturnType<typeof eventOf>> => !!e)
                    .map(e => (
                      <li key={e.id}>
                        <Link href={`/timeline?id=${e.id}`}>
                          <b>{yearLabel(e.year)}</b>
                          <h4>{e.title}</h4>
                          <p>{e.summary}</p>
                        </Link>
                      </li>
                    ))}
                </ol>
                <Link className="btn primary" href="/ai">
                  Hỏi trợ lý AI về câu chuyện này
                </Link>
              </>
            )}
          </aside>
        </>
      )}
    </div>
  )
}
