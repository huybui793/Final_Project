'use client'
import {useCallback, useEffect, useRef, useState} from 'react'
import {ArrowUp, Check, Copy, FileText, Paperclip, Sparkles, X} from 'lucide-react'
import {getDocumentStatus, sendAIMessage} from '@/lib/api'
import type {DocJob} from '@/lib/types'

type Turn = {text: string; role: 'user' | 'assistant'}
type Phase = 'uploading' | 'queued' | 'processing' | 'done' | 'duplicate' | 'error'
type Doc = {
  key: string
  name: string
  phase: Phase
  progress: number
  jobId?: string
  pages?: number | null
  eta?: number | null
  error?: string
}

const MAX_DOCS = 3 // số tài liệu hiển thị cùng lúc (khớp MAX_ACTIVE_DOCS_PER_USER ở backend)
const MAX_MB = 20 // khớp MAX_PDF_BYTES ở backend
const POLL_MS = 3000
const POLL_LIMIT_MS = 30 * 60 * 1000
const isPdf = (f: File) => f.type === 'application/pdf' || /\.pdf$/i.test(f.name)
const isActive = (d: Doc) => !!d.jobId && (d.phase === 'queued' || d.phase === 'processing')

function stateText(d: Doc) {
  switch (d.phase) {
    case 'uploading':
      return d.progress < 100 ? `Đang tải lên… ${d.progress}%` : 'Đang kiểm tra tài liệu…'
    case 'queued':
      return 'Đang chờ đến lượt xử lý…'
    case 'processing': {
      if (!d.pages) return 'Đang đọc tài liệu…'
      const minutes = Math.max(1, Math.ceil((d.eta ?? 0) / 60))
      return `Đang nạp ${d.pages} trang vào trợ lý (khoảng ${minutes} phút)…`
    }
    case 'done':
      return d.pages ? `Đã thêm vào trợ lý · ${d.pages} trang` : 'Đã thêm vào trợ lý'
    case 'duplicate':
      return 'Tài liệu này đã có trong trợ lý'
    case 'error':
      return d.error || 'Không xử lý được tài liệu'
  }
}

export function Chat({suggestions}: {suggestions: string[]}) {
  const [turns, setTurns] = useState<Turn[]>([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState('')
  const [docs, setDocs] = useState<Doc[]>([])
  const [dragging, setDragging] = useState(false)
  const end = useRef<HTMLDivElement>(null)
  const picker = useRef<HTMLInputElement>(null)
  const docsRef = useRef<Doc[]>([])
  const xhrs = useRef(new Map<string, XMLHttpRequest>())
  const fails = useRef(new Map<string, number>())
  const seq = useRef(0)
  const dragDepth = useRef(0)
  docsRef.current = docs
  // Đang tải lên hoặc nạp PDF: chưa cho đặt câu hỏi vì trợ lý chưa có đủ tư liệu.
  const indexing = docs.some(d => d.phase === 'uploading' || d.phase === 'queued' || d.phase === 'processing')

  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView({block: 'nearest'})
  }, [turns])

  async function send(t: string) {
    if (busy || indexing || !t.trim()) return
    setBusy(true)
    setText('')
    setStatus('')
    setTurns(v => [...v, {text: t.trim(), role: 'user'}])
    try {
      const answer = await sendAIMessage(t.slice(0, 2000))
      setTurns(v => [...v, {text: answer, role: 'assistant'}])
    } catch {
      setStatus('Không thể nhận câu trả lời. Vui lòng gửi lại.')
      setText(t)
    } finally {
      setBusy(false)
    }
  }

  /* ---------- Tài liệu PDF ---------- */
  const patchDoc = useCallback((key: string, changes: Partial<Doc>) => {
    setDocs(v => v.map(d => (d.key === key ? {...d, ...changes} : d)))
  }, [])

  const applyJob = useCallback(
    (key: string, job: DocJob) => {
      patchDoc(key, {
        jobId: job.id,
        phase: job.status,
        pages: job.pages,
        eta: job.eta_seconds,
        error: job.error ?? undefined,
        progress: 100,
      })
    },
    [patchDoc],
  )

  function upload(file: File, key: string) {
    const xhr = new XMLHttpRequest()
    xhrs.current.set(key, xhr)
    xhr.open('POST', '/api/documents')
    xhr.upload.onprogress = e => {
      if (e.lengthComputable) patchDoc(key, {progress: Math.round((e.loaded / e.total) * 100)})
    }
    xhr.onload = () => {
      xhrs.current.delete(key)
      let data: (Partial<DocJob> & {detail?: unknown}) | null = null
      try {
        data = JSON.parse(xhr.responseText)
      } catch {}
      if (xhr.status >= 200 && xhr.status < 300 && data?.id) {
        applyJob(key, data as DocJob)
      } else {
        patchDoc(key, {
          phase: 'error',
          error: typeof data?.detail === 'string' ? data.detail : 'Tải lên thất bại. Vui lòng thử lại.',
        })
      }
    }
    xhr.onerror = () => {
      xhrs.current.delete(key)
      patchDoc(key, {phase: 'error', error: 'Không kết nối được máy chủ.'})
    }
    const form = new FormData()
    form.append('file', file)
    xhr.send(form)
  }

  function addFiles(list: FileList | File[] | null) {
    const files = Array.from(list ?? [])
    if (!files.length) return
    const problems = new Set<string>()
    let room = MAX_DOCS - docsRef.current.length
    for (const f of files) {
      if (!isPdf(f)) problems.add(`“${f.name}”: chỉ hỗ trợ tệp PDF.`)
      else if (f.size === 0) problems.add(`“${f.name}” là tệp rỗng.`)
      else if (f.size > MAX_MB * 1024 * 1024) problems.add(`“${f.name}” vượt quá ${MAX_MB} MB.`)
      else if (room <= 0) problems.add(`Chỉ xử lý tối đa ${MAX_DOCS} tài liệu cùng lúc.`)
      else {
        room--
        const key = 'd' + ++seq.current
        setDocs(v => [...v, {key, name: f.name, phase: 'uploading', progress: 0}])
        upload(f, key)
      }
    }
    setStatus([...problems].join(' '))
  }

  function removeDoc(key: string) {
    xhrs.current.get(key)?.abort()
    xhrs.current.delete(key)
    fails.current.delete(key)
    setDocs(v => v.filter(d => d.key !== key))
  }

  // Hỏi lại trạng thái các tài liệu đang được nạp ở backend.
  const pollKey = docs.filter(isActive).map(d => d.jobId).join(',')
  useEffect(() => {
    if (!pollKey) return
    const started = Date.now()
    let running = false
    const timer = setInterval(async () => {
      if (running) return
      running = true
      const active = docsRef.current.filter(isActive)
      await Promise.all(
        active.map(async d => {
          try {
            applyJob(d.key, await getDocumentStatus(d.jobId!))
            fails.current.delete(d.key)
          } catch {
            const n = (fails.current.get(d.key) ?? 0) + 1
            fails.current.set(d.key, n)
            if (n >= 5) {
              patchDoc(d.key, {phase: 'error', error: 'Mất kết nối khi theo dõi tiến trình. Hãy tải lại trang để kiểm tra.'})
            }
          }
        }),
      )
      if (Date.now() - started > POLL_LIMIT_MS) {
        active.forEach(d => patchDoc(d.key, {phase: 'error', error: 'Xử lý quá lâu. Vui lòng thử lại sau.'}))
      }
      running = false
    }, POLL_MS)
    return () => clearInterval(timer)
  }, [pollKey, applyJob, patchDoc])

  // Hủy các lần tải lên dở dang khi rời trang.
  useEffect(() => {
    const map = xhrs.current
    return () => map.forEach(x => x.abort())
  }, [])

  const hasFiles = (e: React.DragEvent) => Array.from(e.dataTransfer?.types ?? []).includes('Files')
  const dropProps = {
    onDragEnter: (e: React.DragEvent) => {
      if (!hasFiles(e)) return
      e.preventDefault()
      dragDepth.current++
      setDragging(true)
    },
    onDragOver: (e: React.DragEvent) => {
      if (hasFiles(e)) e.preventDefault()
    },
    onDragLeave: (e: React.DragEvent) => {
      if (!hasFiles(e)) return
      dragDepth.current = Math.max(0, dragDepth.current - 1)
      if (!dragDepth.current) setDragging(false)
    },
    onDrop: (e: React.DragEvent) => {
      if (!hasFiles(e)) return
      e.preventDefault()
      dragDepth.current = 0
      setDragging(false)
      addFiles(e.dataTransfer.files)
    },
  }

  return (
    <div className="paper">
      <div className="chat-list" aria-live="polite">
        {turns.map((t, i) => (
          <div key={i} className={'bubble ' + t.role}>
            <small>{t.role === 'user' ? 'Bạn' : 'Trợ lý Sử Việt'}</small>
            {t.text}
            {t.role === 'assistant' && (
              <button
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(t.text)
                    setStatus('Đã sao chép câu trả lời.')
                  } catch {
                    setStatus('Trình duyệt chưa cho phép sao chép.')
                  }
                }}
              >
                <Copy size={13} /> Sao chép
              </button>
            )}
          </div>
        ))}
        {busy && <p>Trợ lý đang tìm tư liệu…</p>}
        <div ref={end} />
      </div>
      <small>
        <Sparkles size={14} className="inline" /> {turns.length ? 'Tiếp tục khám phá' : 'Gợi ý câu hỏi'}
      </small>
      <div className="suggestions">
        {suggestions
          .filter(s => !turns.some(t => t.text === s))
          .slice(0, turns.length ? 2 : 4)
          .map(s => (
            <button disabled={busy || indexing} key={s} onClick={() => send(s)}>
              {s}
            </button>
          ))}
      </div>

      <div className={'doc-drop' + (dragging ? ' over' : '')} {...dropProps}>
        {docs.length > 0 && (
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
                  onClick={() => removeDoc(d.key)}
                  aria-label={(d.phase === 'uploading' ? 'Hủy tải lên ' : 'Ẩn khỏi danh sách ') + d.name}
                >
                  <X size={14} />
                </button>
              </li>
            ))}
          </ul>
        )}
        <form
          className="composer"
          onSubmit={e => {
            e.preventDefault()
            send(text)
          }}
        >
          <button
            type="button"
            className="btn doc-attach"
            aria-label="Đính kèm tài liệu PDF"
            title={docs.length >= MAX_DOCS ? `Tối đa ${MAX_DOCS} tài liệu cùng lúc` : 'Đính kèm tài liệu PDF'}
            disabled={docs.length >= MAX_DOCS}
            onClick={() => picker.current?.click()}
          >
            <Paperclip size={19} />
          </button>
          <input
            ref={picker}
            type="file"
            hidden
            multiple
            accept="application/pdf,.pdf"
            onChange={e => {
              addFiles(e.target.files)
              e.target.value = '' // cho phép chọn lại cùng một tệp
            }}
          />
          <textarea
            maxLength={2000}
            rows={2}
            aria-label="Câu hỏi của bạn"
            placeholder={indexing ? 'Đang nạp tài liệu, vui lòng chờ xong rồi đặt câu hỏi…' : 'Bạn muốn tìm hiểu điều gì về lịch sử Việt Nam?'}
            disabled={indexing}
            value={text}
            onChange={e => setText(e.target.value)}
            onPaste={e => {
              if (e.clipboardData.files.length) {
                e.preventDefault()
                addFiles(e.clipboardData.files)
              }
            }}
            onKeyDown={e => {
              if (e.nativeEvent.isComposing || e.keyCode === 229) return
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                send(text)
              }
            }}
          />
          <button className="btn primary" aria-label="Gửi câu hỏi" disabled={busy || indexing || !text.trim()}>
            <ArrowUp size={20} />
          </button>
        </form>
      </div>
      <p className="muted mt-3">
        Trợ lý trả lời dựa trên tài liệu đã được nạp vào hệ thống. Hãy đối chiếu với tài liệu lịch sử. Bạn có thể
        đính kèm PDF (tối đa {MAX_MB} MB); tài liệu bạn tải lên chỉ mình bạn dùng để hỏi (tài liệu do giáo viên tải được dùng chung cho cả lớp).
      </p>
      <p role="status">{status}</p>
    </div>
  )
}
