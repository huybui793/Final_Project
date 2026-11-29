'use client'
/**
 * Tài liệu PDF trong kho chung: nguồn chính của trợ lý AI.
 *
 * Trợ lý chỉ gợi ý video YouTube khi tài liệu không trả lời được, nên bổ sung đúng tài liệu
 * cho giai đoạn học sinh hay hỏi là cách tốt nhất để học sinh không cần dùng tới video.
 * Chọn "bổ sung cho giai đoạn" -> khi tải xong, câu hỏi chưa có tài liệu của giai đoạn đó
 * được đánh dấu đã xử lý.
 */
import {useCallback, useEffect, useRef, useState} from 'react'
import {Trash2, Upload} from 'lucide-react'
import {DocumentList} from '@/components/documents/document-list'
import {MAX_DOCS, MAX_MB, useDocuments} from '@/components/documents/use-documents'
import {deleteSharedDocument, getGaps, getSharedDocuments, resolveGapTopic} from '@/lib/api/knowledge'
import type {GapTopic, SharedDocument} from '@/lib/types'

export function DocumentsPanel({initialTopic = ''}: {initialTopic?: string}) {
  const [shared, setShared] = useState<SharedDocument[]>([])
  const [gapTopics, setGapTopics] = useState<GapTopic[]>([])
  const [topic, setTopic] = useState(initialTopic)
  const [message, setMessage] = useState('')
  const picker = useRef<HTMLInputElement>(null)
  const uploads = useDocuments(setMessage)
  const finished = useRef(new Set<string>())

  const load = useCallback(async () => {
    const [docs, gaps] = await Promise.all([getSharedDocuments(), getGaps()])
    if (docs.error) setMessage(docs.error)
    setShared(docs.data ?? [])
    setGapTopics(gaps.data?.topics ?? [])
  }, [])

  useEffect(() => {
    load()
  }, [load])

  // Mỗi tài liệu vừa nạp xong: tải lại danh sách và (nếu đã chọn) đánh dấu giai đoạn đã có tài liệu.
  useEffect(() => {
    const done = uploads.docs.filter(d => d.phase === 'done' && !finished.current.has(d.key))
    if (!done.length) return
    done.forEach(d => finished.current.add(d.key))
    ;(async () => {
      if (topic) {
        const r = await resolveGapTopic(topic)
        if (r.data?.resolved)
          setMessage(`Đã đánh dấu ${r.data.resolved} câu hỏi của giai đoạn "${topic}" là đã có tài liệu.`)
      }
      load()
    })()
  }, [uploads.docs, topic, load])

  async function remove(doc: SharedDocument) {
    if (!confirm(`Gỡ "${doc.name}" khỏi kho chung? Trợ lý sẽ không dùng tài liệu này nữa.`)) return
    const r = await deleteSharedDocument(doc.id)
    setMessage(r.error || `Đã gỡ "${doc.name}".`)
    load()
  }

  return (
    <>
      <p className="muted">
        Tài liệu tải lên ở đây vào <b>kho chung</b>: mọi học sinh hỏi đều được trả lời từ tài liệu này. Trợ lý
        chỉ gợi ý video YouTube khi tài liệu không có câu trả lời, nên bổ sung tài liệu cho các giai đoạn ở
        tab "Câu hỏi chưa có tài liệu" là cách tốt nhất.
      </p>

      <div className={'doc-drop kb-upload' + (uploads.dragging ? ' over' : '')} {...uploads.dropProps}>
        <label className="kb-label" htmlFor="kb-topic">
          Tài liệu này bổ sung cho giai đoạn (không bắt buộc)
        </label>
        <select id="kb-topic" value={topic} onChange={e => setTopic(e.target.value)}>
          <option value="">Không chọn</option>
          {gapTopics.map(t => (
            <option key={t.topic} value={t.topic}>
              {t.topic} ({t.count} câu hỏi chưa có tài liệu)
            </option>
          ))}
          {topic && !gapTopics.some(t => t.topic === topic) && <option value={topic}>{topic}</option>}
        </select>
        <DocumentList docs={uploads.docs} onRemove={uploads.removeDoc} />
        <button
          type="button"
          className="btn primary"
          disabled={uploads.docs.length >= MAX_DOCS}
          onClick={() => picker.current?.click()}
        >
          <Upload size={16} /> Chọn tệp PDF hoặc kéo thả vào đây
        </button>
        <input
          ref={picker}
          type="file"
          hidden
          multiple
          accept="application/pdf,.pdf"
          onChange={e => {
            uploads.addFiles(e.target.files)
            e.target.value = ''
          }}
        />
        <small className="muted">
          Tối đa {MAX_MB} MB, 100 trang mỗi tệp, {MAX_DOCS} tệp cùng lúc. PDF phải có chữ (không phải ảnh
          scan) và thuộc chủ đề lịch sử.
        </small>
      </div>

      {message && <p className="ad-msg">{message}</p>}

      <h3 className="mt-6">Tài liệu trong kho chung</h3>
      {shared.length === 0 ? (
        <p className="empty">Kho chung chưa có tài liệu nào.</p>
      ) : (
        <table className="ad-table">
          <thead>
            <tr>
              <th>Tài liệu</th>
              <th>Số trang</th>
              <th>Người tải</th>
              <th>Ngày nạp</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {shared.map(d => (
              <tr key={d.id}>
                <td>{d.name}</td>
                <td>{d.pages ?? '—'}</td>
                <td>{d.uploaded_by || '—'}</td>
                <td>
                  {d.indexed_at ? new Date(d.indexed_at.replace(' ', 'T')).toLocaleDateString('vi-VN') : '—'}
                </td>
                <td>
                  <button type="button" aria-label={'Gỡ ' + d.name} onClick={() => remove(d)}>
                    <Trash2 size={15} />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
