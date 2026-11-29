'use client'
/**
 * Tải PDF lên kho tri thức của trợ lý và theo dõi tiến trình nạp.
 *
 * Luồng một tài liệu: uploading (gửi file, có % tiến độ) -> queued -> processing -> done | duplicate | error.
 * Gửi bằng XMLHttpRequest (không phải fetch) để biết được % tải lên. Sau khi backend nhận file,
 * cứ POLL_MS lại hỏi trạng thái tác vụ cho đến khi xong.
 */
import {useCallback, useEffect, useRef, useState} from 'react'
import {getDocumentStatus} from '@/lib/api/chat'
import type {DocJob} from '@/lib/types'

export type DocPhase = 'uploading' | 'queued' | 'processing' | 'done' | 'duplicate' | 'error'
export type Doc = {
  key: string
  name: string
  phase: DocPhase
  progress: number
  jobId?: string
  pages?: number | null
  eta?: number | null
  error?: string
}

export const MAX_DOCS = 3 // khớp settings.max_active_uploads_per_user ở backend
export const MAX_MB = 20 // khớp settings.max_pdf_bytes ở backend
const POLL_MS = 3000
const POLL_LIMIT_MS = 30 * 60 * 1000
const MAX_POLL_FAILURES = 5

const isPdf = (f: File) => f.type === 'application/pdf' || /\.pdf$/i.test(f.name)
const isActive = (d: Doc) => !!d.jobId && (d.phase === 'queued' || d.phase === 'processing')

export function stateText(d: Doc): string {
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

export function useDocuments(onProblem: (message: string) => void) {
  const [docs, setDocs] = useState<Doc[]>([])
  const [dragging, setDragging] = useState(false)
  const docsRef = useRef<Doc[]>([])
  const xhrs = useRef(new Map<string, XMLHttpRequest>())
  const failures = useRef(new Map<string, number>())
  const seq = useRef(0)
  const dragDepth = useRef(0)
  docsRef.current = docs

  // Đang tải lên hoặc nạp PDF: chưa cho đặt câu hỏi vì trợ lý chưa có đủ tư liệu.
  const indexing = docs.some(d => d.phase === 'uploading' || d.phase === 'queued' || d.phase === 'processing')

  const patchDoc = useCallback((key: string, changes: Partial<Doc>) => {
    setDocs(v => v.map(d => (d.key === key ? {...d, ...changes} : d)))
  }, [])

  const applyJob = useCallback(
    (key: string, job: DocJob) =>
      patchDoc(key, {
        jobId: job.id,
        phase: job.status,
        pages: job.pages,
        eta: job.eta_seconds,
        error: job.error ?? undefined,
        progress: 100,
      }),
    [patchDoc],
  )

  function upload(file: File, key: string) {
    const xhr = new XMLHttpRequest()
    xhrs.current.set(key, xhr)
    xhr.open('POST', '/api/documents') // route của Next.js, chuyển tiếp sang backend kèm token
    xhr.upload.onprogress = e => {
      if (e.lengthComputable) patchDoc(key, {progress: Math.round((e.loaded / e.total) * 100)})
    }
    xhr.onload = () => {
      xhrs.current.delete(key)
      let data: (Partial<DocJob> & {detail?: unknown}) | null = null
      try {
        data = JSON.parse(xhr.responseText)
      } catch {}
      if (xhr.status >= 200 && xhr.status < 300 && data?.id) applyJob(key, data as DocJob)
      else
        patchDoc(key, {
          phase: 'error',
          error: typeof data?.detail === 'string' ? data.detail : 'Tải lên thất bại. Vui lòng thử lại.',
        })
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
    onProblem([...problems].join(' '))
  }

  function removeDoc(key: string) {
    xhrs.current.get(key)?.abort()
    xhrs.current.delete(key)
    failures.current.delete(key)
    setDocs(v => v.filter(d => d.key !== key))
  }

  // Hỏi lại trạng thái các tài liệu đang được nạp ở backend.
  const pollKey = docs
    .filter(isActive)
    .map(d => d.jobId)
    .join(',')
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
            failures.current.delete(d.key)
          } catch {
            const n = (failures.current.get(d.key) ?? 0) + 1
            failures.current.set(d.key, n)
            if (n >= MAX_POLL_FAILURES)
              patchDoc(d.key, {
                phase: 'error',
                error: 'Mất kết nối khi theo dõi tiến trình. Hãy tải lại trang.',
              })
          }
        }),
      )
      if (Date.now() - started > POLL_LIMIT_MS)
        active.forEach(d => patchDoc(d.key, {phase: 'error', error: 'Xử lý quá lâu. Vui lòng thử lại sau.'}))
      running = false
    }, POLL_MS)
    return () => clearInterval(timer)
  }, [pollKey, applyJob, patchDoc])

  // Hủy các lần tải lên dở dang khi rời trang.
  useEffect(() => {
    const map = xhrs.current
    return () => map.forEach(x => x.abort())
  }, [])

  // Kéo thả file vào khung soạn câu hỏi.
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

  return {docs, indexing, dragging, dropProps, addFiles, removeDoc}
}
