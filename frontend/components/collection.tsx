'use client'
import {useState} from 'react'
import {Search, LayoutGrid, List, ArrowDownUp, ChevronDown, ArrowRight} from 'lucide-react'
import Link from 'next/link'
import './collection.css'
import {EVENTS} from '@/lib/data/timeline-data'
import type {Entry, Period} from '@/lib/types'
const fold = (s: string) => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/đ/g, 'd')
export function Collection({
  items,
  periods,
  isLibrary,
  initialId,
  initialPeriod,
}: {
  items: Entry[]
  periods: Period[]
  isLibrary: boolean
  initialId?: string
  initialPeriod?: string
}) {
  const [q, setQ] = useState(''),
    [period, setPeriod] = useState(initialPeriod || ''),
    [category, setCategory] = useState(''),
    [list, setList] = useState(!isLibrary),
    [asc, setAsc] = useState(true)
  const out = items
    .filter(
      e =>
        (!period || e.period === period) &&
        (!category || e.category === category) &&
        fold(e.title + ' ' + e.description).includes(fold(q)),
    )
    .sort((a, b) => (isLibrary ? 0 : (a.year - b.year) * (asc ? 1 : -1)))
  if (initialId) {
    const index = out.findIndex(e => e.id === initialId)
    if (index > 0) out.unshift(...out.splice(index, 1))
  }
  return (
    <>
      <div className="toolbar">
        <label className="search-field">
          <Search size={16} />
          <input
            placeholder={isLibrary ? 'Tìm kiếm tư liệu…' : 'Tìm kiếm sự kiện…'}
            aria-label="Tìm kiếm trong danh mục"
            value={q}
            onChange={e => setQ(e.target.value)}
          />
        </label>
        <select aria-label="Lọc theo thời kỳ" value={period} onChange={e => setPeriod(e.target.value)}>
          <option value="">Tất cả thời kỳ</option>
          {Array.from(new Set([...periods.map(p => p.title), ...items.map(e => e.period)])).map(s => (
            <option key={s}>{s}</option>
          ))}
        </select>
        <select aria-label="Lọc theo thể loại" value={category} onChange={e => setCategory(e.target.value)}>
          <option value="">Tất cả thể loại</option>
          {(isLibrary
            ? ['Hình ảnh', 'Văn bản', 'Bản đồ', 'Hiện vật']
            : ['Triều đại', 'Chiến tranh', 'Kinh tế', 'Văn hóa', 'Chính trị', 'Khoa học', 'Xã hội']
          ).map(s => (
            <option key={s}>{s}</option>
          ))}
        </select>
        {!isLibrary && (
          <button className="btn" onClick={() => setAsc(!asc)}>
            <ArrowDownUp size={15} />
            {asc ? 'Cũ đến mới' : 'Mới đến cũ'}
          </button>
        )}
        <button className="btn" onClick={() => setList(!list)}>
          {list ? <LayoutGrid size={16} /> : <List size={16} />} {list ? 'Dạng lưới' : 'Danh sách'}
        </button>
      </div>
      <small aria-live="polite">
        {out.length} {isLibrary ? 'tư liệu' : 'sự kiện'}
      </small>
      <div className={list ? 'list-catalog ' + (isLibrary ? '' : 'axis') : 'catalog'}>
        {out.map(e => (
          <details key={e.id} open={initialId === e.id || undefined} className="collection-card">
            <summary>
              <img
                src={e.image}
                loading="lazy"
                alt=""
                style={{
                  objectPosition: `${[...e.id].reduce((a, ch) => a + ch.charCodeAt(0) * 7, 0) % 100}% ${[...e.id].reduce((a, ch) => a + ch.charCodeAt(0) * 13, 0) % 100}%`,
                }}
              />
              <div className="collection-info">
                <small>{isLibrary ? e.category : e.date}</small>
                <h3>{e.title}</h3>
                <p className="era-line">
                  {e.period}
                  {isLibrary && e.date ? ' · ' + e.date : ''}
                </p>
                {isLibrary && <p className="brief">{e.description}</p>}
                <ChevronDown className="jump" size={15} />
              </div>
            </summary>
            <div className="detail-text">
              <p>{e.description}</p>
              {isLibrary &&
                (e.related || []).map(t => EVENTS.find(v => v.title === t)).filter(Boolean).length > 0 && (
                  <>
                    <small>Sự kiện liên quan</small>
                    <div className="rel">
                      {(e.related || [])
                        .map(t => EVENTS.find(v => v.title === t))
                        .filter((v): v is NonNullable<typeof v> => !!v)
                        .map(v => (
                          <Link key={v.id} href={`/timeline?id=${v.id}`}>
                            {v.title}
                            <ArrowRight size={12} />
                          </Link>
                        ))}
                    </div>
                  </>
                )}
              <small>
                {e.date} · {e.category}
              </small>
              <small>Nguồn: {e.source}</small>
            </div>
          </details>
        ))}
      </div>
      {!out.length && (
        <div className="empty">
          Chưa có {isLibrary ? 'tư liệu' : 'sự kiện'} phù hợp với bộ lọc này.
          <button
            className="btn"
            onClick={() => {
              setPeriod('')
              setCategory('')
              setQ('')
            }}
          >
            Xóa bộ lọc
          </button>
        </div>
      )}
    </>
  )
}
