'use client'
/**
 * Duyệt ghi chú video do AI tạo.
 *
 *   Trái : hàng chờ (video được nhiều học sinh cần nhất lên đầu), lọc theo trạng thái.
 *   Phải : chi tiết một video. Giáo viên có thể
 *          - sửa ghi chú (mỗi dòng "[mm:ss] nội dung") rồi Duyệt -> vào kho chung cho mọi học sinh,
 *          - Từ chối kèm lý do -> gỡ khỏi kho, học sinh được báo lý do,
 *          - Tạo lại -> AI xem lại video (khi ghi chú thiếu hoặc sai nhiều),
 *          - Tin cậy kênh -> các video sau của kênh này tự vào kho chung, không cần duyệt.
 */
import {useCallback, useEffect, useState} from 'react'
import {CheckCircle2, ExternalLink, RefreshCw, ShieldCheck, XCircle} from 'lucide-react'
import {
  addChannel,
  approveVideo,
  getVideoDetail,
  getVideoQueue,
  regenerateVideo,
  rejectVideo,
} from '@/lib/api/knowledge'
import type {NoteStatus, VideoNote, VideoNoteDetail} from '@/lib/types'

const STATUSES: [NoteStatus, string][] = [
  ['pending', 'Chờ duyệt'],
  ['approved', 'Đã duyệt'],
  ['rejected', 'Đã từ chối'],
  ['processing', 'Đang tạo'],
  ['failed', 'Lỗi'],
]

type Message = {ok: boolean; text: string} | null

export function VideoReview() {
  const [status, setStatus] = useState<NoteStatus>('pending')
  const [queue, setQueue] = useState<VideoNote[]>([])
  const [selected, setSelected] = useState<VideoNoteDetail | null>(null)
  const [draft, setDraft] = useState('')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<Message>(null)

  const loadQueue = useCallback(async () => {
    const r = await getVideoQueue(status)
    if (r.error) setMessage({ok: false, text: r.error})
    setQueue(r.data ?? [])
  }, [status])

  useEffect(() => {
    setSelected(null)
    loadQueue()
  }, [loadQueue])

  async function open(videoId: string) {
    const r = await getVideoDetail(videoId)
    if (!r.data) return setMessage({ok: false, text: r.error || 'Không tải được ghi chú.'})
    setSelected(r.data)
    setDraft(r.data.points_text)
    setReason('')
    setMessage(null)
  }

  /** Chạy một thao tác, báo kết quả, tải lại hàng chờ. */
  async function act(run: () => Promise<{error?: string}>, okText: string, keepOpen = false) {
    if (!selected) return
    setBusy(true)
    const r = await run()
    setBusy(false)
    if (r.error) return setMessage({ok: false, text: r.error})
    setMessage({ok: true, text: okText})
    await loadQueue()
    if (keepOpen) await open(selected.video_id)
    else setSelected(null)
  }

  const edited = !!selected && draft.trim() !== selected.points_text.trim()

  return (
    <div className="kb-review">
      <div className="kb-queue">
        <select
          value={status}
          onChange={e => setStatus(e.target.value as NoteStatus)}
          aria-label="Lọc theo trạng thái"
        >
          {STATUSES.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        {queue.length === 0 && <p className="empty">Không có ghi chú nào ở trạng thái này.</p>}
        <ul>
          {queue.map(v => (
            <li key={v.video_id} className={selected?.video_id === v.video_id ? 'current' : ''}>
              <button type="button" onClick={() => open(v.video_id)}>
                <span>{v.title}</span>
                <small>
                  {v.channel_title} · {v.request_count ?? 1} học sinh cần · {v.topic || 'Chưa rõ giai đoạn'}
                </small>
              </button>
            </li>
          ))}
        </ul>
      </div>

      <div className="kb-detail">
        {message && <p className={'ad-msg ' + (message.ok ? 'ok-text' : 'error-text')}>{message.text}</p>}
        {!selected ? (
          <p className="empty">Chọn một video bên trái để xem và duyệt ghi chú.</p>
        ) : (
          <article className="tile">
            <small>
              {selected.topic || 'Chưa rõ giai đoạn'} · {selected.request_count ?? 1} học sinh đã yêu cầu
            </small>
            <h3>
              <a href={selected.url} target="_blank" rel="noreferrer">
                {selected.title} <ExternalLink size={15} />
              </a>
            </h3>
            <p>
              Kênh: {selected.channel_title || 'không rõ'}
              {selected.channel_trusted && ' · kênh tin cậy'}
              {selected.reviewed_by &&
                ` · ${selected.status === 'rejected' ? 'Từ chối' : 'Duyệt'} bởi ${selected.reviewed_by}`}
            </p>
            {selected.summary && <p className="muted">{selected.summary}</p>}
            {selected.review_note && <p className="error-text">Lý do từ chối: {selected.review_note}</p>}
            {selected.error && <p className="error-text">{selected.error}</p>}

            <label className="kb-label" htmlFor="kb-notes">
              Ghi chú (mỗi dòng một ý, dạng <code>[mm:ss] nội dung</code>). Hãy mở video để đối chiếu trước
              khi duyệt.
            </label>
            <textarea
              id="kb-notes"
              className="kb-notes"
              rows={14}
              value={draft}
              onChange={e => setDraft(e.target.value)}
              disabled={selected.status !== 'pending'}
            />

            <div className="kb-actions">
              {selected.status === 'pending' && (
                <button
                  className="btn primary"
                  disabled={busy}
                  onClick={() =>
                    act(
                      () => approveVideo(selected.video_id, edited ? draft : undefined),
                      edited
                        ? 'Đã duyệt ghi chú đã sửa.'
                        : 'Đã duyệt. Mọi học sinh giờ dùng được ghi chú này.',
                    )
                  }
                >
                  <CheckCircle2 size={16} /> {edited ? 'Duyệt bản đã sửa' : 'Duyệt'}
                </button>
              )}
              {(selected.status === 'pending' || selected.status === 'failed') && (
                <button
                  className="btn"
                  disabled={busy}
                  onClick={() =>
                    act(() => regenerateVideo(selected.video_id), 'Đang cho AI xem lại video…', true)
                  }
                >
                  <RefreshCw size={16} /> Tạo lại ghi chú
                </button>
              )}
              {selected.channel_id && !selected.channel_trusted && (
                <button
                  className="btn"
                  disabled={busy}
                  onClick={() =>
                    act(
                      () => addChannel(selected.channel_id!, selected.channel_title || ''),
                      'Đã thêm kênh tin cậy. Video sau của kênh này sẽ tự vào kho chung.',
                      true,
                    )
                  }
                >
                  <ShieldCheck size={16} /> Tin cậy kênh này
                </button>
              )}
            </div>

            {(selected.status === 'pending' || selected.status === 'approved') && (
              <div className="kb-reject">
                <input
                  className="field"
                  placeholder="Lý do từ chối (học sinh sẽ thấy lý do này)"
                  value={reason}
                  maxLength={500}
                  onChange={e => setReason(e.target.value)}
                />
                <button
                  className="btn"
                  disabled={busy || !reason.trim()}
                  onClick={() =>
                    act(
                      () => rejectVideo(selected.video_id, reason.trim()),
                      'Đã từ chối và gỡ ghi chú khỏi kho.',
                    )
                  }
                >
                  <XCircle size={16} /> Từ chối
                </button>
              </div>
            )}
          </article>
        )}
      </div>
    </div>
  )
}
