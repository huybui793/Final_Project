'use client'
import {Check, FileText, X} from 'lucide-react'
import {type Doc, stateText} from './use-documents'

/** Danh sách PDF đang tải / đã nạp, hiện ngay trên ô soạn câu hỏi. */
export function DocumentList({docs, onRemove}: {docs: Doc[]; onRemove: (key: string) => void}) {
  if (!docs.length) return null
  return (
    <ul className="doc-list" aria-label="Tài liệu đính kèm" aria-live="polite">
      {docs.map(d => (
        <li key={d.key} className={'doc-chip ' + d.phase}>
          <FileText size={18} aria-hidden />
          <div className="doc-info">
            <span className="doc-name" title={d.name}>
              {d.name}
            </span>
            <small className="doc-state">{stateText(d)}</small>
          </div>
          {d.phase === 'uploading' && (
            <span className="doc-bar" aria-hidden>
              <span style={{width: d.progress + '%'}} />
            </span>
          )}
          {(d.phase === 'queued' || d.phase === 'processing') && <span className="doc-spin" aria-hidden />}
          {(d.phase === 'done' || d.phase === 'duplicate') && <Check size={16} aria-hidden />}
          <button
            type="button"
            className="doc-x"
            onClick={() => onRemove(d.key)}
            aria-label={(d.phase === 'uploading' ? 'Hủy tải lên ' : 'Ẩn khỏi danh sách ') + d.name}
          >
            <X size={14} />
          </button>
        </li>
      ))}
    </ul>
  )
}
