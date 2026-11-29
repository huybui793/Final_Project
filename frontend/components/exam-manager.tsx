'use client'
import {useCallback, useEffect, useState} from 'react'
import {Pencil, Plus, RefreshCw, Trash2} from 'lucide-react'
import {manageDeleteExam, manageGetExam, manageListExams, manageSaveExam} from '@/lib/api/teacher'
import type {ManagedExam, Question} from '@/lib/types'

const TZ = 'Asia/Ho_Chi_Minh'
const fmtDT = (s?: string | null) =>
  s
    ? new Date(s).toLocaleString('vi-VN', {
        timeZone: TZ,
        hour: '2-digit',
        minute: '2-digit',
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
      })
    : '—'
const toInput = (s?: string | null) => {
  if (!s) return ''
  const d = new Date(s)
  if (Number.isNaN(d.getTime())) return ''
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}
const blank = (): Question => ({title: '', options: ['', '', '', ''], answer: 0, explanation: ''})

type Draft = {
  id: string
  title: string
  deadline: string
  origDeadline: string | null
  origInput: string
  mode: string
  duration: string
  questions: Question[]
  submitted: number
  skipped: number
}
type Msg = {ok: boolean; text: string} | null

export function ExamManager({admin = false}: {admin?: boolean}) {
  const [rows, setRows] = useState<ManagedExam[] | null>(null)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState<Msg>(null)
  const [busy, setBusy] = useState(false)
  const [draft, setDraft] = useState<Draft | null>(null)
  const [err, setErr] = useState('')

  const load = useCallback(async () => {
    const r = await manageListExams()
    if (r.error) {
      setError(r.error)
      return
    }
    setError('')
    setRows(r.data ?? [])
  }, [])
  useEffect(() => {
    void load()
  }, [load])

  async function edit(id: string) {
    setMsg(null)
    setErr('')
    setBusy(true)
    const r = await manageGetExam(id)
    setBusy(false)
    if (r.error || !r.data) {
      setMsg({ok: false, text: r.error || 'Không tải được bài kiểm tra.'})
      return
    }
    const d = r.data
    setDraft({
      id: d.id,
      title: d.title,
      deadline: toInput(d.deadline),
      origDeadline: d.deadline,
      origInput: toInput(d.deadline),
      mode: d.mode || 'practice',
      duration: d.duration ? String(d.duration) : '',
      questions: d.questions.length ? d.questions : [blank()],
      submitted: d.submitted,
      skipped: d.skipped,
    })
  }

  async function save() {
    if (!draft) return
    const title = draft.title.trim()
    if (!title) {
      setErr('Tên bài kiểm tra không được để trống.')
      return
    }
    let mins: number | null = null
    if (draft.mode === 'test' && !draft.duration.trim()) {
      setErr('Bài kiểm tra bắt buộc có thời gian làm bài.')
      return
    }
    if (draft.duration.trim()) {
      mins = Number(draft.duration)
      if (!Number.isInteger(mins) || mins < 1 || mins > 300) {
        setErr('Thời gian làm bài phải là số phút từ 1 đến 300.')
        return
      }
    }
    if (!draft.questions.length) {
      setErr('Bài kiểm tra cần ít nhất 1 câu hỏi.')
      return
    }
    const bad = draft.questions.findIndex(q => !q.title.trim() || q.options.some(o => !o.trim()))
    if (bad >= 0) {
      setErr(`Câu ${bad + 1} chưa điền đủ nội dung.`)
      return
    }
    // Giữ nguyên hạn cũ nếu người dùng không đổi, để bài đã hết hạn vẫn sửa được tên
    const dl = draft.deadline
      ? draft.deadline === draft.origInput && draft.origDeadline
        ? draft.origDeadline
        : new Date(draft.deadline).toISOString()
      : null
    setErr('')
    setBusy(true)
    const r = await manageSaveExam(draft.id, {
      title,
      deadline: dl,
      duration_minutes: mins,
      questions: draft.questions,
    })
    setBusy(false)
    if (r.error) {
      setErr(r.error)
      return
    }
    setDraft(null)
    setMsg({ok: true, text: 'Đã lưu bài kiểm tra.'})
    void load()
  }

  async function remove(e: ManagedExam) {
    const extra = e.submitted
      ? ` ${e.submitted} học sinh đã nộp bài này (điểm của họ vẫn được giữ trong Kết quả học tập).`
      : ''
    if (
      !window.confirm(
        `Xóa bài kiểm tra "${e.title}"? Học sinh sẽ không thấy bài này nữa.${extra} Không thể hoàn tác.`,
      )
    )
      return
    setBusy(true)
    setMsg(null)
    const r = await manageDeleteExam(e.id)
    setBusy(false)
    if (r.error) {
      setMsg({ok: false, text: r.error})
      return
    }
    if (draft?.id === e.id) setDraft(null)
    setMsg({ok: true, text: 'Đã xóa bài kiểm tra.'})
    void load()
  }

  const setQ = (i: number, patch: Partial<Question>) =>
    setDraft(d => d && {...d, questions: d.questions.map((q, k) => (k === i ? {...q, ...patch} : q))})
  const setOpt = (i: number, j: number, v: string) =>
    setDraft(
      d =>
        d && {
          ...d,
          questions: d.questions.map((q, k) =>
            k === i ? {...q, options: q.options.map((o, m) => (m === j ? v : o))} : q,
          ),
        },
    )
  const addQ = () => setDraft(d => d && {...d, questions: [...d.questions, blank()]})
  const delQ = (i: number) => setDraft(d => d && {...d, questions: d.questions.filter((_, k) => k !== i)})

  if (error && !rows)
    return (
      <div className="notice">
        <p style={{margin: '0 0 10px'}}>Không tải được danh sách bài kiểm tra: {error}</p>
        <button className="btn sm" onClick={() => void load()}>
          Thử lại
        </button>
      </div>
    )
  if (!rows) return <p>Đang tải…</p>

  const now = Date.now()

  return (
    <>
      <div className="mgr-bar">
        <span className="ad-sub">
          {rows.length} bài kiểm tra{admin ? ' (tất cả giáo viên)' : ' của bạn'}
        </span>
        <button className="btn sm" onClick={() => void load()} disabled={busy}>
          <RefreshCw size={13} />
          Tải lại
        </button>
      </div>
      {error && (
        <p role="alert" className="exam-err" style={{marginBottom: 12}}>
          {error}
        </p>
      )}
      {msg && (
        <p role="status" className="ad-msg" style={{color: msg.ok ? 'var(--ink)' : 'var(--rose)'}}>
          {msg.text}
        </p>
      )}

      {draft && (
        <div className="tile mgr-editor">
          <div className="section-row">
            <h3>Chỉnh sửa bài kiểm tra</h3>
            <button className="btn sm" onClick={() => setDraft(null)} disabled={busy}>
              Hủy
            </button>
          </div>
          {draft.submitted > 0 && (
            <div className="notice" style={{margin: '12px 0'}}>
              Đã có {draft.submitted} học sinh nộp bài này. Sửa câu hỏi hoặc đáp án sẽ không tính lại điểm đã
              nộp.
            </div>
          )}
          {draft.skipped > 0 && (
            <div className="notice" style={{margin: '12px 0'}}>
              Có {draft.skipped} câu cũ có dữ liệu không đọc được nên không hiện ở đây. Lưu bài sẽ xóa các câu
              đó.
            </div>
          )}
          <div className="exam-form" style={{maxWidth: 'none', marginTop: 12}}>
            <label>
              Tên bài kiểm tra
              <input
                className="field"
                value={draft.title}
                onChange={e => setDraft({...draft, title: e.target.value})}
              />
            </label>
            <div className="exam-row">
              <label>
                Thời gian làm bài (phút, để trống nếu không giới hạn)
                <input
                  className="field"
                  type="number"
                  min={1}
                  max={300}
                  step={1}
                  value={draft.duration}
                  onChange={e => setDraft({...draft, duration: e.target.value})}
                />
              </label>
              <label>
                Hạn nộp (để trống nếu không giới hạn)
                <input
                  className="field"
                  type="datetime-local"
                  value={draft.deadline}
                  onChange={e => setDraft({...draft, deadline: e.target.value})}
                />
              </label>
            </div>
          </div>

          <div className="q-list">
            {draft.questions.map((q, i) => (
              <div className="q-card" key={i}>
                <div className="q-head">
                  <small>Câu {i + 1}</small>
                  <button
                    type="button"
                    className="icon-btn"
                    aria-label={`Xóa câu ${i + 1}`}
                    disabled={draft.questions.length <= 1}
                    onClick={() => delQ(i)}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
                <textarea
                  className="field"
                  rows={2}
                  value={q.title}
                  onChange={e => setQ(i, {title: e.target.value})}
                />
                {q.options.map((o, j) => (
                  <div className="q-opt" key={j}>
                    <input
                      type="radio"
                      name={'mgr-ans' + i}
                      checked={q.answer === j}
                      onChange={() => setQ(i, {answer: j})}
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
                    onChange={e => setQ(i, {explanation: e.target.value})}
                  />
                </label>
              </div>
            ))}
          </div>
          <button className="btn" onClick={addQ} disabled={busy}>
            <Plus size={15} />
            Thêm câu hỏi
          </button>

          {err && (
            <p role="alert" className="exam-err" style={{marginTop: 14}}>
              {err}
            </p>
          )}
          <div className="actions">
            <button className="btn primary" onClick={() => void save()} disabled={busy}>
              {busy ? 'Đang lưu…' : 'Lưu thay đổi'}
            </button>
            <button className="btn" onClick={() => setDraft(null)} disabled={busy}>
              Hủy
            </button>
          </div>
        </div>
      )}

      <div className="table-wrap">
        <table className="ad-table">
          <thead>
            <tr>
              <th>Tên bài</th>
              {admin && <th>Người tạo</th>}
              <th>Câu</th>
              <th>Hạn nộp</th>
              <th>Loại</th>
              <th>Làm bài (phút)</th>
              <th>Trạng thái</th>
              <th>Đã nộp</th>
              <th>Điểm TB</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map(e => {
              const closed = !!e.deadline && Date.parse(e.deadline) < now
              return (
                <tr key={e.id}>
                  <td>
                    {e.title}
                    <br />
                    <small className="ad-sub">Tạo {fmtDT(e.created_at)}</small>
                  </td>
                  {admin && <td>{e.owner}</td>}
                  <td>{e.question_count}</td>
                  <td>{e.deadline ? fmtDT(e.deadline) : 'Không giới hạn'}</td>
                  <td>{e.mode === 'test' ? 'Kiểm tra' : 'Luyện tập'}</td>
                  <td>{e.duration ?? '—'}</td>
                  <td>
                    <span className={'ad-badge ' + (closed ? 'closed' : 'open')}>
                      {closed ? 'Đã hết hạn' : 'Đang mở'}
                    </span>
                  </td>
                  <td>
                    {e.submitted}
                    {e.mode === 'test' && !!e.leaves_students && (
                      <>
                        <br />
                        <small className="ad-sub">
                          {e.leaves_students} HS rời tab ({e.leaves_total} lần)
                        </small>
                      </>
                    )}
                  </td>
                  <td
                    className={
                      'ad-pct ' +
                      (e.avg_percent === null
                        ? ''
                        : e.avg_percent < 50
                          ? 'low'
                          : e.avg_percent >= 80
                            ? 'high'
                            : '')
                    }
                  >
                    {e.avg_percent === null ? '—' : e.avg_percent + '%'}
                  </td>
                  <td>
                    <div className="ad-actions">
                      <button
                        className="icon-btn"
                        aria-label={'Sửa ' + e.title}
                        disabled={busy}
                        onClick={() => void edit(e.id)}
                      >
                        <Pencil size={16} />
                      </button>
                      <button
                        className="icon-btn"
                        aria-label={'Xóa ' + e.title}
                        disabled={busy}
                        onClick={() => void remove(e)}
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </td>
                </tr>
              )
            })}
            {!rows.length && (
              <tr>
                <td colSpan={admin ? 10 : 9} className="empty">
                  Chưa có bài kiểm tra nào.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  )
}
