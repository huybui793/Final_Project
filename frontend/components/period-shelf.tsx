'use client'
import {useRef, useState} from 'react'
import Link from 'next/link'
import {ArrowLeft, ArrowRight} from 'lucide-react'
import type {Period} from '@/lib/types'
export function PeriodShelf({periods}: {periods: Period[]}) {
  const ref = useRef<HTMLDivElement>(null)
  const [index, setIndex] = useState(0)
  const shift = (d: number) =>
    ref.current?.scrollBy({
      left: d * ((ref.current?.firstElementChild?.clientWidth || 220) + 14),
      behavior: 'smooth',
    })
  return (
    <section className="period-section">
      <div className="eyebrow">
        <span className="rule" />
        Những dòng chảy đan xen
      </div>
      <div className="section-row">
        <div>
          <h2>Các thời kỳ lịch sử</h2>
          <p>Những chặng đường nối tiếp nhau tạo nên hình hài Việt Nam hôm nay.</p>
        </div>
        <div className="pager">
          <button aria-label="Thời kỳ trước" disabled={index === 0} onClick={() => shift(-1)}>
            <ArrowLeft />
          </button>
          <button aria-label="Thời kỳ tiếp theo" disabled={index === 2} onClick={() => shift(1)}>
            <ArrowRight />
          </button>
        </div>
      </div>
      <div
        className="shelf"
        ref={ref}
        onScroll={() => {
          const el = ref.current!
          setIndex(el.scrollLeft < 2 ? 0 : el.scrollLeft + el.clientWidth >= el.scrollWidth - 2 ? 2 : 1)
        }}
      >
        {periods.map((p, i) => (
          <Link
            key={p.id}
            href={'/timeline?period=' + encodeURIComponent(p.title)}
            className="era"
            style={{backgroundImage: `linear-gradient(0deg,#141411ed,transparent 100%),url(${p.image})`}}
          >
            <div className="era-top">
              <small>THỜI KỲ 0{i + 1}</small>
              {i === 0 && <small className="here">BẠN ĐANG Ở</small>}
            </div>
            <div>
              <small>{p.date}</small>
              <h3>{p.title}</h3>
            </div>
          </Link>
        ))}
      </div>
    </section>
  )
}
