'use client'
/**
 * Nhận thông báo thời gian thực từ backend (qua /api/events) khi đã đăng nhập.
 *
 *   session_changed                     admin khóa / đổi vai trò / xóa tài khoản -> kiểm tra lại phiên ngay
 *   exam_published, exam_updated, ...   giáo viên giao / sửa / xóa bài -> chuông thông báo tải lại
 *   video_ready, video_approved, ...    ghi chú video của học sinh có kết quả -> hiện thông báo nhỏ
 *
 * EventSource tự kết nối lại khi mất mạng (backend gửi "retry: 3000").
 */
import {useEffect, useState} from 'react'
import {mutate} from 'swr'
import {X} from 'lucide-react'
import {requestSessionCheck} from './session-watch'

type Toast = {id: number; text: string}
type EventData = {title?: string; review_note?: string; mode?: string}
const TOAST_MS = 10000

const VIDEO_MESSAGES: Record<string, (d: EventData) => string> = {
  video_ready: d => `Ghi chú video "${d.title}" đã sẵn sàng. Bạn có thể hỏi lại trợ lý.`,
  video_approved: d => `Ghi chú video "${d.title}" đã được giáo viên kiểm duyệt.`,
  video_rejected: d => `Ghi chú video "${d.title}" bị từ chối${d.review_note ? ': ' + d.review_note : '.'}`,
  video_failed: d => `Chưa tạo được ghi chú cho video "${d.title}".`,
}
const ASSIGNMENT_EVENTS = ['exam_published', 'exam_updated', 'exam_deleted', 'submitted']

export function Realtime({active}: {active: boolean}) {
  const [toasts, setToasts] = useState<Toast[]>([])

  useEffect(() => {
    if (!active) return
    const show = (text: string) => {
      const id = Date.now() + Math.random()
      setToasts(v => [...v.slice(-2), {id, text}])
      setTimeout(() => setToasts(v => v.filter(t => t.id !== id)), TOAST_MS)
    }
    const read = (e: Event): EventData => {
      try {
        return JSON.parse((e as MessageEvent).data)
      } catch {
        return {}
      }
    }

    const source = new EventSource('/api/events')
    source.addEventListener('session_changed', () => requestSessionCheck())
    for (const type of ASSIGNMENT_EVENTS) {
      source.addEventListener(type, e => {
        mutate('assignments') // chuông thông báo (notification-bell.tsx) tải lại danh sách bài
        if (type === 'exam_published') show(`Giáo viên vừa giao bài mới: ${read(e).title}`)
      })
    }
    for (const [type, message] of Object.entries(VIDEO_MESSAGES)) {
      source.addEventListener(type, e => show(message(read(e))))
    }
    return () => source.close()
  }, [active])

  if (!toasts.length) return null
  return (
    <div className="toast-stack" role="status" aria-live="polite">
      {toasts.map(t => (
        <div key={t.id} className="toast">
          <p>{t.text}</p>
          <button aria-label="Đóng thông báo" onClick={() => setToasts(v => v.filter(x => x.id !== t.id))}>
            <X size={15} />
          </button>
        </div>
      ))}
    </div>
  )
}
