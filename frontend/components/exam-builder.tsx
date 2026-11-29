'use client'
import {useState, useTransition} from 'react'
import {useRouter} from 'next/navigation'
import {Trash2, Sparkles, Send, ShieldCheck, Dumbbell} from 'lucide-react'
import './exam-modes.css'
import {teacherPublishExam} from '@/lib/api/teacher'
import type {Question} from '@/lib/types'

const MAX_MB = 20
const toLocalInput = (d: Date) =>
  new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)

export function ExamBuilder() {
  const router = useRouter()
  const [file, setFile] = useState<File | null>(null)
  const [count, setCount] = useState(10)
  const [level, setLevel] = useState('Trung bình')
  const [focus, setFocus] = useState('')
  const [title, setTitle] = useState('')
  const [deadline, setDeadline] = useState('')
  const [duration, setDuration] = useState('')
  const [mode, setMode] = useState<'test' | 'practice'>('test')
  const [qs, setQs] = useState<Question[]>([])
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [pending, start] = useTransition()

  async function generate() {
    if (!file) return
    if (file.size > MAX_MB * 1024 * 1024) {
      setErr(`File quá lớn (tối đa ${MAX_MB}MB).`)
      return
    }
    setBusy(true)
    setErr('')
    try {
      const body = new FormData()
      body.append('file', file)
      body.append('count', String(count))
      body.append('level', level)
      body.append('focus', focus.trim())
      const res = await fetch('/api/teacher/generate', {method: 'POST', body})
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        const d = data?.detail
        const msg =
          typeof d === 'string' ? d : Array.isArray(d) ? d.map((x: {msg?: string}) => x.msg).join('; ') : ''
        throw Error(
          msg
            ? `Lỗi ${res.status}: ${msg}`
            : `Lỗi ${res.status}: máy chủ trả về dữ liệu không đọc được. Xem terminal để biết chi tiết.`,
        )
      }
      setQs(data.questions)
      setTitle(data.title || file.name.replace(/\.pdf$/i, ''))
      setDuration(String(Math.max(5, data.questions.length)))
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Không tạo được đề. Vui lòng thử lại.')
    } finally {
      setBusy(false)
    }
  }

  const upd = (i: number, patch: Partial<Question>) =>
    setQs(qs.map((q, k) => (k === i ? {...q, ...patch} : q)))
  const setOpt = (i: number, j: number, v: string) =>
    upd(i, {options: qs[i].options.map((o, k) => (k === j ? v : o))})
  const remove = (i: number) => setQs(qs.filter((_, k) => k !== i))

  function publish() {
    if (!title.trim()) {
      setErr('Hãy đặt tên cho bài kiểm tra.')
      return
    }
    if (!qs.length) {
      setErr('Bài kiểm tra cần ít nhất 1 câu hỏi.')
      return
    }
    if (deadline && new Date(deadline).getTime() <= Date.now()) {
      setErr('Hạn nộp phải ở thời điểm trong tương lai.')
      return
    }
    let mins: number | null = null
    if (mode === 'test' && !duration.trim()) {
      setErr('Bài kiểm tra cần đặt thời gian làm bài (từ 1 đến 300 phút).')
      return
    }
    if (duration.trim()) {
      mins = Number(duration)
      if (!Number.isInteger(mins) || mins < 1 || mins > 300) {
        setErr('Thời gian làm bài phải là số phút từ 1 đến 300.')
        return
      }
    }
    const bad = qs.findIndex(q => !q.title.trim() || q.options.some(o => !o.trim()))
    if (bad >= 0) {
      setErr(`Câu ${bad + 1} chưa điền đủ nội dung.`)
      return
    }
    setErr('')
    start(async () => {
      const r = await teacherPublishExam(
        title.trim(),
        qs,
        deadline ? new Date(deadline).toISOString() : null,
        mins,
        mode,
      )
      if (r.error) {
        setErr(r.error)
        return
      }
      router.push('/teacher')
      router.refresh()
    })
  }

  if (!qs.length)
    return (
      <div className="tile exam-form">
        <label>
          Tài liệu (PDF, tối đa {MAX_MB}MB)
          <input
            className="field"
            type="file"
            accept="application/pdf,.pdf"
            onChange={e => setFile(e.target.files?.[0] ?? null)}
          />
        </label>
        <div className="exam-row">
          <label>
            Số câu hỏi
            <select value={count} onChange={e => setCount(Number(e.target.value))}>
              {[5, 10, 15, 20].map(n => (
                <option key={n} value={n}>
                  {n} câu
                </option>
              ))}
            </select>
          </label>
          <label>
            Mức độ
            <select value={level} onChange={e => setLevel(e.target.value)}>
              {['Cơ bản', 'Trung bình', 'Nâng cao'].map(l => (
                <option key={l}>{l}</option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Trọng tâm (không bắt buộc)
          <input
            className="field"
            placeholder="Ví dụ: tập trung vào các cuộc khởi nghĩa"
            value={focus}
            onChange={e => setFocus(e.target.value)}
          />
        </label>
        <button className="btn primary" disabled={!file || busy} onClick={generate}>
          {busy ? (
            <>Đang đọc tài liệu và soạn câu hỏi…</>
          ) : (
            <>
              <Sparkles size={16} />
              Tạo đề bằng AI
            </>
          )}
        </button>
        {busy && <p className="muted">Quá trình có thể mất 20–60 giây, vui lòng không đóng trang.</p>}
        {err && (
          <p role="alert" className="exam-err">
            {err}
          </p>
        )}
      </div>
    )

  return (
    <>
      <div className="tile exam-form" style={{maxWidth: 'none'}}>
        <fieldset className="mode-pick">
          <legend>Loại bài</legend>
          <label className={'mode-card' + (mode === 'test' ? ' on' : '')}>
            <input type="radio" name="mode" checked={mode === 'test'} onChange={() => setMode('test')} />
            <ShieldCheck size={20} />
            <b>Bài kiểm tra</b>
            <span>
              Học sinh vào làm sẽ bị khóa: có đồng hồ đếm ngược trên đầu, rời tab hoặc thoát toàn màn hình sẽ
              bị cảnh báo và quá 3 lần thì tự nộp bài. Bắt buộc đặt thời gian.
            </span>
          </label>
          <label className={'mode-card' + (mode === 'practice' ? ' on' : '')}>
            <input
              type="radio"
              name="mode"
              checked={mode === 'practice'}
              onChange={() => setMode('practice')}
            />
            <Dumbbell size={20} />
            <b>Luyện tập</b>
            <span>Làm bình thường, có thể chuyển tab. Chỉ có đồng hồ đếm ngược nếu bạn đặt thời gian.</span>
          </label>
        </fieldset>
        <label>
          Tên bài
          <input className="field" value={title} onChange={e => setTitle(e.target.value)} />
        </label>
        <div className="exam-row">
          <label>
            {mode === 'test'
              ? 'Thời gian làm bài (phút, bắt buộc)'
              : 'Thời gian làm bài (phút, để trống nếu không giới hạn)'}
            <input
              className="field"
              type="number"
              min={1}
              max={300}
              step={1}
              placeholder="Ví dụ: 15"
              value={duration}
              onChange={e => setDuration(e.target.value)}
            />
          </label>
          <label>
            Hạn nộp (để trống nếu không giới hạn)
            <input
              className="field"
              type="datetime-local"
              min={toLocalInput(new Date())}
              value={deadline}
              onChange={e => setDeadline(e.target.value)}
            />
          </label>
        </div>
        <p className="muted">
          Học sinh có tối đa số phút trên kể từ lúc bấm bắt đầu và phải nộp trước hạn nộp. Hết giờ, bài tự
          động được nộp.
        </p>
        <p className="muted">
          AI đã soạn {qs.length} câu. Hãy đọc lại, sửa nội dung và chọn đáp án đúng trước khi đăng.
        </p>
      </div>

      <div className="q-list">
        {qs.map((q, i) => (
          <div className="q-card" key={i}>
            <div className="q-head">
              <small>Câu {i + 1}</small>
              <button
                type="button"
                className="icon-btn"
                aria-label={`Xóa câu ${i + 1}`}
                onClick={() => remove(i)}
              >
                <Trash2 size={16} />
              </button>
            </div>
            <textarea
              className="field"
              rows={2}
              value={q.title}
              onChange={e => upd(i, {title: e.target.value})}
            />
            {q.options.map((o, j) => (
              <div className="q-opt" key={j}>
                <input
                  type="radio"
                  name={'ans' + i}
                  checked={q.answer === j}
                  onChange={() => upd(i, {answer: j})}
                  aria-label={`Chọn đáp án ${j + 1} là đúng`}
                />
                <input className="field" value={o} onChange={e => setOpt(i, j, e.target.value)} />
              </div>
            ))}
            <label className="q-exp">
              Giải thích
              <textarea
                className="field"
                rows={2}
                value={q.explanation}
                onChange={e => upd(i, {explanation: e.target.value})}
              />
            </label>
          </div>
        ))}
      </div>

      {err && (
        <p role="alert" className="exam-err">
          {err}
        </p>
      )}
      <div className="actions">
        <button className="btn primary" disabled={pending} onClick={publish}>
          <Send size={16} />
          {pending ? 'Đang đăng…' : mode === 'test' ? 'Đăng bài kiểm tra' : 'Đăng bài luyện tập'}
        </button>
        <button
          className="btn"
          disabled={pending}
          onClick={() => {
            setQs([])
            setErr('')
          }}
        >
          Tạo lại
        </button>
      </div>
    </>
  )
}
