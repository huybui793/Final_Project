'use client'
import {useEffect, useState} from 'react'
import {Clock} from 'lucide-react'

const pad = (n: number) => String(n).padStart(2, '0')

export function DeadlineBadge({deadline}: {deadline?: string | null}) {
  const end = deadline ? new Date(deadline).getTime() : NaN
  const [now, setNow] = useState<number | null>(null)

  useEffect(() => {
    if (Number.isNaN(end)) return
    setNow(Date.now())
    const id = setInterval(() => {
      const t = Date.now()
      setNow(t)
      if (t >= end) clearInterval(id)
    }, 1000)
    return () => clearInterval(id)
  }, [end])

  if (Number.isNaN(end)) return null

  const date = new Date(end).toLocaleString('vi-VN', {
    timeZone: 'Asia/Ho_Chi_Minh',
    hour: '2-digit',
    minute: '2-digit',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  })

  // Lần render đầu (trước khi có giờ của trình duyệt): chỉ hiện ngày nộp
  if (now === null)
    return (
      <div className="deadline">
        <Clock size={13} />
        <span>Hạn nộp: {date}</span>
      </div>
    )

  const ms = end - now
  if (ms <= 0)
    return (
      <div className="deadline expired">
        <Clock size={13} />
        <span>Hạn nộp: {date}</span>
        <span className="left">Đã hết hạn</span>
      </div>
    )

  const s = Math.floor(ms / 1000)
  const d = Math.floor(s / 86400),
    h = Math.floor((s % 86400) / 3600),
    m = Math.floor((s % 3600) / 60),
    sec = s % 60
  const text = d > 0 ? `Còn ${d} ngày ${h} giờ ${m} phút` : `Còn ${pad(h)}:${pad(m)}:${pad(sec)}`
  const level = ms < 3600000 ? 'urgent' : ms < 86400000 ? 'soon' : ''

  return (
    <div className={`deadline ${level}`}>
      <Clock size={13} />
      <span>Hạn nộp: {date}</span>
      <span className="left">{text}</span>
    </div>
  )
}
