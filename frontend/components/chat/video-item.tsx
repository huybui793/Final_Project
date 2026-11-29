'use client'
/**
 * Một video gợi ý + nút "Học từ video này".
 *
 * Bấm nút -> backend cho Gemini xem video và tạo ghi chú (mất khoảng 30–90 giây, chạy nền).
 * Component tự hỏi lại trạng thái mỗi POLL_MS cho tới khi xong. Khi ghi chú sẵn sàng,
 * học sinh hỏi lại là trợ lý trả lời được (kèm nhãn "chưa kiểm duyệt" cho tới khi giáo viên duyệt).
 */
import {useEffect, useState} from 'react'
import {BookOpenCheck, ExternalLink, Loader2} from 'lucide-react'
import {getVideoNote, learnVideo} from '@/lib/api/chat'
import type {ChatVideo, NoteStatus, VideoNote} from '@/lib/types'

const POLL_MS = 5000
const MAX_MINUTES = 30 // khớp MAX_VIDEO_MINUTES ở backend

const STATUS_TEXT: Record<NoteStatus, string> = {
  processing: 'Đang xem video và ghi chép… (khoảng 1 phút)',
  pending: 'Đã có ghi chú. Bạn hỏi lại được ngay; câu trả lời sẽ ghi rõ là chưa được giáo viên kiểm duyệt.',
  approved: 'Ghi chú đã được kiểm duyệt và có trong kho tư liệu chung.',
  rejected: 'Giáo viên đã từ chối ghi chú của video này.',
  failed: 'Chưa tạo được ghi chú.',
}

function minutes(seconds?: number | null) {
  return seconds ? `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}` : ''
}

type Props = {video: ChatVideo; onReady: () => void}

export function VideoItem({video, onReady}: Props) {
  const [status, setStatus] = useState<NoteStatus | null>(video.note_status ?? null)
  const [note, setNote] = useState<VideoNote | null>(null)
  const [error, setError] = useState('')
  const tooLong = (video.duration_seconds ?? 0) > MAX_MINUTES * 60

  // Đang xử lý -> hỏi lại trạng thái định kỳ.
  useEffect(() => {
    if (status !== 'processing' || !video.video_id) return
    const timer = setInterval(async () => {
      const r = await getVideoNote(video.video_id!)
      if (!r.data) return
      setNote(r.data)
      setStatus(r.data.status)
    }, POLL_MS)
    return () => clearInterval(timer)
  }, [status, video.video_id])

  async function learn() {
    setError('')
    const r = await learnVideo(video.video_id!)
    if (r.error || !r.data) return setError(r.error || 'Không gửi được yêu cầu.')
    setNote(r.data)
    setStatus(r.data.status)
  }

  const detail =
    status === 'rejected' && note?.review_note
      ? `${STATUS_TEXT.rejected} Lý do: ${note.review_note}`
      : status === 'failed' && note?.error
        ? note.error
        : status
          ? STATUS_TEXT[status]
          : ''

  return (
    <li className="video-item">
      <a href={video.url} target="_blank" rel="noreferrer">
        <ExternalLink size={14} aria-hidden /> {video.title}
      </a>
      <small>
        {video.channel_title}
        {video.duration_seconds ? ` · ${minutes(video.duration_seconds)}` : ''}
      </small>
      {video.video_id && (
        <div className="video-learn">
          {(status === null || status === 'failed') && !tooLong && (
            <button type="button" className="btn" onClick={learn}>
              <BookOpenCheck size={15} /> Học từ video này
            </button>
          )}
          {status === 'processing' && <Loader2 size={15} className="spin" aria-hidden />}
          {tooLong && status === null && (
            <small>Video dài hơn {MAX_MINUTES} phút nên chưa tạo được ghi chú.</small>
          )}
          {detail && <small>{detail}</small>}
          {(status === 'pending' || status === 'approved') && (
            <button type="button" className="btn" onClick={onReady}>
              Hỏi lại câu này
            </button>
          )}
          {error && <small className="error-text">{error}</small>}
        </div>
      )}
    </li>
  )
}
