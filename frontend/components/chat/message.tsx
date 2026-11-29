'use client'
/** Một tin nhắn trong khung chat: câu hỏi của học sinh hoặc câu trả lời của trợ lý (kèm nguồn, video, mốc thời gian). */
import Link from 'next/link'
import {Clock3, Copy, ShieldAlert} from 'lucide-react'
import {PERIODS} from '@/lib/data/timeline-data'
import type {ChatVideo, TimeHint} from '@/lib/types'
import {VideoItem} from './video-item'

export type Turn = {
  role: 'user' | 'assistant'
  text: string
  sources?: string[]
  videos?: ChatVideo[]
  unverified?: boolean
  timeHint?: TimeHint | null
  question?: string // câu hỏi đã sinh ra câu trả lời này (để "Hỏi lại")
}

/** Năm (hoặc khoảng năm) trong câu hỏi -> giai đoạn tương ứng trên dòng thời gian. */
function periodOfHint(hint?: TimeHint | null) {
  const year =
    hint?.years?.[0] ?? (hint?.ranges?.[0] ? Math.round((hint.ranges[0][0] + hint.ranges[0][1]) / 2) : null)
  if (year === null || year === undefined) return null
  return PERIODS.find(p => p.from <= year && year <= p.to) ?? null
}

type Props = {turn: Turn; onCopy: (text: string) => void; onAsk: (question: string) => void}

export function Message({turn, onCopy, onAsk}: Props) {
  if (turn.role === 'user') {
    return (
      <div className="bubble user">
        <small>Bạn</small>
        {turn.text}
      </div>
    )
  }
  const period = periodOfHint(turn.timeHint)
  return (
    <div className="bubble assistant">
      <small>Trợ lý Sử Việt</small>
      {turn.unverified && (
        <p className="badge-unverified">
          <ShieldAlert size={14} aria-hidden /> Có dùng ghi chú video chưa được giáo viên kiểm duyệt
        </p>
      )}
      {turn.text}

      {!!turn.sources?.length && (
        <div className="bubble-meta">
          <b>Nguồn tư liệu</b>
          <ul>
            {turn.sources.map(s => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </div>
      )}

      {!!turn.videos?.length && (
        <div className="bubble-meta">
          <b>Video tham khảo</b>
          <ul className="video-list">
            {turn.videos.map(v => (
              <VideoItem key={v.url} video={v} onReady={() => turn.question && onAsk(turn.question)} />
            ))}
          </ul>
        </div>
      )}

      <div className="bubble-actions">
        {period && (
          <Link className="btn" href={'/timeline?period=' + encodeURIComponent(period.title)}>
            <Clock3 size={13} /> Xem giai đoạn {period.title} trên dòng thời gian
          </Link>
        )}
        <button type="button" onClick={() => onCopy(turn.text)}>
          <Copy size={13} /> Sao chép
        </button>
      </div>
    </div>
  )
}
