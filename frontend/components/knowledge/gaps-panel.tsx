'use client'
/**
 * Câu hỏi học sinh đã hỏi mà kho tài liệu chưa trả lời được, gộp theo giai đoạn lịch sử.
 * Giáo viên dùng để biết nên bổ sung tài liệu ở đâu, rồi đánh dấu "Đã bổ sung".
 */
import {useCallback, useEffect, useState} from 'react'
import {getGaps, resolveGapTopic} from '@/lib/api/knowledge'
import type {GapSummary} from '@/lib/types'

const date = (iso: string) => new Date(iso).toLocaleString('vi-VN', {dateStyle: 'short', timeStyle: 'short'})

export function GapsPanel({onUpload}: {onUpload: (topic: string) => void}) {
  const [data, setData] = useState<GapSummary | null>(null)
  const [includeResolved, setIncludeResolved] = useState(false)
  const [message, setMessage] = useState('')

  const load = useCallback(async () => {
    const r = await getGaps(includeResolved)
    if (r.error) setMessage(r.error)
    setData(r.data ?? null)
  }, [includeResolved])

  useEffect(() => {
    load()
  }, [load])

  async function resolve(topic: string) {
    if (!confirm(`Đánh dấu đã bổ sung tài liệu cho giai đoạn "${topic}"?`)) return
    const r = await resolveGapTopic(topic)
    setMessage(r.error || `Đã đánh dấu ${r.data?.resolved ?? 0} câu hỏi là đã xử lý.`)
    load()
  }

  return (
    <>
      <p className="muted">
        Khi tài liệu chưa có câu trả lời, trợ lý gợi ý video và ghi lại câu hỏi ở đây. Cách tốt nhất là bổ
        sung tài liệu cho giai đoạn đó (nút "Tải tài liệu cho giai đoạn này"); ghi chú video ở tab "Duyệt ghi
        chú video" là phương án tạm khi chưa có tài liệu.
      </p>
      <label className="kb-check">
        <input
          type="checkbox"
          checked={includeResolved}
          onChange={e => setIncludeResolved(e.target.checked)}
        />{' '}
        Hiện cả câu hỏi đã xử lý
      </label>
      {message && <p className="ad-msg">{message}</p>}
      {data && data.topics.length === 0 && <p className="empty">Chưa có câu hỏi nào cần bổ sung tài liệu.</p>}
      <div className="kb-gaps">
        {data?.topics.map(t => (
          <details key={t.topic} className="tile" open={data.topics.length <= 3}>
            <summary>
              <h3>{t.topic}</h3>
              <span className="muted">
                {t.count} lượt hỏi · {t.students} học sinh · gần nhất {date(t.last_asked)}
              </span>
            </summary>
            <table className="ad-table">
              <thead>
                <tr>
                  <th>Câu hỏi</th>
                  <th>Số lần</th>
                  <th>Lần cuối</th>
                </tr>
              </thead>
              <tbody>
                {t.questions.map(q => (
                  <tr key={q.question}>
                    <td>{q.question}</td>
                    <td>{q.count}</td>
                    <td>{date(q.last_asked)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!includeResolved && (
              <div className="kb-actions">
                <button className="btn primary" onClick={() => onUpload(t.topic)}>
                  Tải tài liệu cho giai đoạn này
                </button>
                <button className="btn" onClick={() => resolve(t.topic)}>
                  Đánh dấu đã xử lý
                </button>
              </div>
            )}
          </details>
        ))}
      </div>
    </>
  )
}
