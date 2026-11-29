'use client'
import {useEffect, useRef, useState} from 'react'
import Link from 'next/link'
import {useRouter} from 'next/navigation'
import {mutate as globalMutate} from 'swr'
import {ArrowRight, BookOpenCheck, Check, Clock3, ShieldCheck} from 'lucide-react'
import './exam-modes.css'
import {startQuiz, submitQuiz} from '@/lib/api/quizzes'
import type {Quiz, Result} from '@/lib/types'
import {Button} from '@/components/ui/button'
import {DeadlineBadge} from '@/components/deadline-badge'

const MAX_LEAVES = 3 // số lần được rời khỏi bài kiểm tra trước khi bị tự nộp
const pad = (n: number) => String(n).padStart(2, '0')
const fmt = (s: number) => {
  const h = Math.floor(s / 3600),
    m = Math.floor((s % 3600) / 60)
  return h > 0 ? `${h}:${pad(m)}:${pad(s % 60)}` : `${pad(m)}:${pad(s % 60)}`
}

// Mốc kết thúc: hết thời gian làm bài, nhưng không vượt quá hạn nộp (trừ 3 giây để kịp gửi)
function limitOf(q: Quiz): number | null {
  if (!q.duration) return null
  let end = Date.now() + q.duration * 60000
  if (q.deadline) {
    const d = new Date(q.deadline).getTime() - 3000
    if (d < end) end = d
  }
  return end
}

export function Practice({quizzes}: {quizzes: Quiz[]}) {
  const router = useRouter()
  const [now, setNow] = useState(0)
  useEffect(() => {
    setNow(Date.now())
    const id = setInterval(() => setNow(Date.now()), 5000)
    return () => clearInterval(id)
  }, [])
  const expired = (q: Quiz) => !!q.deadline && now > 0 && now > new Date(q.deadline).getTime()

  const [quiz, setQuiz] = useState<Quiz | null>(null)
  const [cat, setCat] = useState('Tất cả')
  const [ans, setAns] = useState<number[]>([])
  const [pick, setPick] = useState(-1)
  const [checked, setChecked] = useState(false)
  const [result, setResult] = useState<Result | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [endAt, setEndAt] = useState<number | null>(null)
  const [left, setLeft] = useState<number | null>(null)
  const [timedOut, setTimedOut] = useState(false)
  const [leaves, setLeaves] = useState(0)
  const [away, setAway] = useState(false)
  const [forced, setForced] = useState(false)
  const leavesRef = useRef(0)
  const lastLeave = useRef(0)
  const wantFs = useRef(false)
  const live = useRef({ans: [] as number[], pick: -1})
  const fired = useRef(false)

  useEffect(() => {
    live.current = {ans, pick}
  }, [ans, pick])

  async function start(q: Quiz | null) {
    if (q && expired(q)) return
    const isTest = q?.mode === 'test'
    if (
      isTest &&
      !window.confirm(
        `BÀI KIỂM TRA: ${q!.duration} phút, đồng hồ chạy ngay khi bạn bắt đầu.\n\n• Bài sẽ chuyển sang toàn màn hình.\n• Không được chuyển tab hoặc thoát toàn màn hình: cảnh báo ${MAX_LEAVES} lần thì bài tự động nộp.\n• Hết giờ bài cũng tự nộp.\n\nBắt đầu làm bài?`,
      )
    )
      return
    if (
      !isTest &&
      q?.duration &&
      !window.confirm(
        `Bài này giới hạn ${q.duration} phút. Đồng hồ chạy ngay khi bạn bắt đầu và bài sẽ tự nộp khi hết giờ. Bắt đầu?`,
      )
    )
      return
    fired.current = false
    leavesRef.current = 0
    lastLeave.current = 0
    setLeaves(0)
    setAway(false)
    setForced(false)
    wantFs.current = isTest
    // Phải gọi requestFullscreen đồng bộ (trước await) thì trình duyệt mới chấp nhận thao tác của người dùng.
    if (isTest) void document.documentElement.requestFullscreen?.().catch(() => {})
    else if (document.fullscreenElement) void document.exitFullscreen?.().catch(() => {})
    // Giờ làm bài do server giữ: lấy thời gian còn lại từ server thay vì tự đếm từ lúc bấm.
    let serverEnd: number | null | undefined
    if (q && q.id.startsWith('exam:')) {
      const r = await startQuiz(q.id)
      if (r.error) {
        wantFs.current = false
        if (document.fullscreenElement) void document.exitFullscreen?.().catch(() => {})
        setError(r.error)
        return
      }
      if (typeof r.remaining === 'number') serverEnd = Date.now() + r.remaining * 1000
    }
    setQuiz(q)
    setAns([])
    setPick(-1)
    setChecked(false)
    setResult(null)
    setError('')
    setTimedOut(false)
    setLeft(null)
    setEndAt(serverEnd !== undefined ? serverEnd : q ? limitOf(q) : null)
  }

  async function submit(a: number[]) {
    if (!quiz) return
    setBusy(true)
    try {
      setResult(await submitQuiz(quiz.id, a, leavesRef.current))
      router.refresh()
      void globalMutate('assignments')
    } catch {
      setError(
        expired(quiz)
          ? 'Bài kiểm tra đã hết hạn nộp, bài làm không được lưu.'
          : 'Chưa thể lưu bài làm. Vui lòng thử lại.',
      )
    } finally {
      setBusy(false)
    }
  }

  async function next() {
    if (!quiz || pick < 0) return
    const a = [...ans, pick]
    if (a.length === quiz.questions.length) await submit(a)
    else {
      setAns(a)
      setPick(-1)
      setChecked(false)
    }
  }

  // Đồng hồ đếm ngược; hết giờ thì tự nộp bài
  useEffect(() => {
    if (!quiz || endAt === null || result) return
    const tick = () => {
      const s = Math.max(0, Math.ceil((endAt - Date.now()) / 1000))
      setLeft(s)
      if (s <= 0 && !fired.current) {
        fired.current = true
        clearInterval(id)
        const cur = live.current
        const a = [...cur.ans]
        while (a.length < quiz.questions.length) a.push(a.length === cur.ans.length ? cur.pick : -1)
        setTimedOut(true)
        void submit(a)
      }
    }
    const id = setInterval(tick, 500)
    tick()
    return () => clearInterval(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [quiz, endAt, result])

  // Bài kiểm tra bị khóa: trình duyệt không cho cấm hẳn việc chuyển tab, nên app phát hiện, cảnh báo và tự nộp khi vượt quá số lần cho phép.
  useEffect(() => {
    if (!quiz || quiz.mode !== 'test' || result) return
    const leave = () => {
      const t = Date.now()
      if (t - lastLeave.current < 1200 || fired.current) return
      lastLeave.current = t
      leavesRef.current += 1
      setLeaves(leavesRef.current)
      setAway(true)
      if (leavesRef.current >= MAX_LEAVES) {
        fired.current = true
        setForced(true)
        const cur = live.current,
          a = [...cur.ans]
        while (a.length < quiz.questions.length) a.push(a.length === cur.ans.length ? cur.pick : -1)
        void submit(a)
      }
    }
    const onVis = () => {
      if (document.hidden) leave()
    }
    const onBlur = () => leave()
    const onFs = () => {
      if (wantFs.current && !document.fullscreenElement) leave()
    }
    const stop = (e: Event) => e.preventDefault()
    const beforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = ''
    }
    document.addEventListener('visibilitychange', onVis)
    window.addEventListener('blur', onBlur)
    document.addEventListener('fullscreenchange', onFs)
    for (const ev of ['contextmenu', 'copy', 'cut', 'paste']) document.addEventListener(ev, stop)
    window.addEventListener('beforeunload', beforeUnload)
    return () => {
      document.removeEventListener('visibilitychange', onVis)
      window.removeEventListener('blur', onBlur)
      document.removeEventListener('fullscreenchange', onFs)
      for (const ev of ['contextmenu', 'copy', 'cut', 'paste']) document.removeEventListener(ev, stop)
      window.removeEventListener('beforeunload', beforeUnload)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [quiz, result])

  // Rời màn hình làm bài (nộp xong hoặc chọn bài khác) thì thoát toàn màn hình.
  useEffect(() => {
    if ((!quiz || result) && document.fullscreenElement) {
      wantFs.current = false
      void document.exitFullscreen?.().catch(() => {})
    }
  }, [quiz, result])

  function backToTest() {
    setAway(false)
    if (wantFs.current && !document.fullscreenElement)
      void document.documentElement.requestFullscreen?.().catch(() => {})
  }

  if (result)
    return (
      <section className="paper tile">
        <small>{quiz?.mode === 'test' ? 'Hoàn thành bài kiểm tra' : 'Hoàn thành bài luyện tập'}</small>
        <h2>
          {result.score} / {result.total} câu đúng
        </h2>
        {timedOut && (
          <p>Hết thời gian làm bài, bài đã được nộp tự động. Các câu chưa trả lời được tính là sai.</p>
        )}
        {forced && (
          <p>
            Bài được nộp tự động vì bạn đã rời khỏi bài kiểm tra quá {MAX_LEAVES} lần. Các câu chưa trả lời
            được tính là sai.
          </p>
        )}
        <p>{result.title} · Kết quả đã được lưu vào nhật ký học tập.</p>
        {result.review && quiz && (
          <ol className="review">
            {quiz.questions.map((q, i) => {
              const r = result.review![i]
              if (!r) return null
              return (
                <li key={i}>
                  <b>{q.title}</b>
                  <p>
                    {r.correct
                      ? 'Đúng'
                      : r.picked >= 0
                        ? 'Sai · bạn chọn ' + String.fromCharCode(65 + r.picked)
                        : 'Bỏ trống'}{' '}
                    · Đáp án đúng: {String.fromCharCode(65 + r.correct_answer)}. {q.options[r.correct_answer]}
                  </p>
                  {r.explanation && <p>{r.explanation}</p>}
                </li>
              )
            })}
          </ol>
        )}
        <div className="actions">
          <Link href="/results" className="btn primary">
            Xem kết quả học tập <ArrowRight size={16} />
          </Link>
          <button className="btn" onClick={() => start(null)}>
            Chọn bài khác
          </button>
        </div>
      </section>
    )

  if (quiz) {
    const curr = quiz.questions[ans.length]
    const locked = timedOut || forced
    const isTest = quiz.mode === 'test'
    // Bài giáo viên giao: không có đáp án ở client, chỉ xem kết quả sau khi nộp.
    const graded = quiz.id.startsWith('exam:')
    const correctIdx = curr.answer ?? -1
    return (
      <section className={'paper tile' + (isTest ? ' locked-quiz' : '')}>
        <div className={'quiz-top' + (isTest ? ' sticky' : '')}>
          {isTest && (
            <span className="mode-tag">
              <ShieldCheck size={13} />
              Bài kiểm tra
            </span>
          )}
          <DeadlineBadge deadline={quiz.deadline} />
          {left !== null && (
            <div
              className={'quiz-timer' + (left <= 60 ? ' urgent' : left <= 300 ? ' soon' : '')}
              role="timer"
              aria-label="Thời gian còn lại"
            >
              <Clock3 size={15} />
              {fmt(left)}
            </div>
          )}
          {isTest && (
            <span className="leaves">
              Đã rời bài {leaves}/{MAX_LEAVES} lần
            </span>
          )}
        </div>
        {isTest && away && !locked && (
          <div className="lock-dim" role="alertdialog" aria-modal="true">
            <div className="lock-box">
              <h3>Bạn vừa rời khỏi bài kiểm tra</h3>
              <p>
                Đây là lần {leaves}/{MAX_LEAVES}. Rời bài thêm {MAX_LEAVES - leaves} lần nữa, bài sẽ tự động
                nộp. Đồng hồ vẫn đang chạy.
              </p>
              <button className="btn primary" onClick={backToTest}>
                Quay lại làm bài
              </button>
            </div>
          </div>
        )}
        <small>
          {quiz.title} · Câu {ans.length + 1}/{quiz.questions.length}
        </small>
        <div className="meter">
          <span style={{width: `${((ans.length + 1) / quiz.questions.length) * 100}%`}} />
        </div>
        <h2>{curr.title}</h2>
        {curr.options.map((a, i) => (
          <button
            key={i}
            disabled={checked || locked}
            className={'answer ' + (pick === i ? 'chosen' : '')}
            onClick={() => setPick(i)}
          >
            {String.fromCharCode(65 + i)}. {a}
            {checked && i === correctIdx && <Check size={16} className="inline" />}
          </button>
        ))}
        {checked && (
          <div className="notice" role="status">
            <b>{pick === correctIdx ? 'Chính xác!' : 'Đáp án đúng: ' + (curr.options[correctIdx] ?? '')}</b>
            <p>{curr.explanation}</p>
          </div>
        )}
        {locked && !error && <p role="status">Đã hết giờ, đang nộp bài…</p>}
        {error && <p role="alert">{error}</p>}
        <div className="actions">
          <Button
            size="lg"
            disabled={pick < 0 || busy || locked}
            onClick={() => (checked || graded ? next() : setChecked(true))}
          >
            {busy
              ? 'Đang lưu…'
              : !checked && !graded
                ? 'Kiểm tra đáp án'
                : ans.length + 1 === quiz.questions.length
                  ? 'Hoàn thành'
                  : 'Câu tiếp theo'}
          </Button>
          {!isTest && (
            <button className="btn" onClick={() => start(null)}>
              Chọn bài khác
            </button>
          )}
        </div>
      </section>
    )
  }

  return (
    <>
      {error && (
        <p role="alert" className="text-sm" style={{color: 'var(--danger,#e5484d)'}}>
          {error}
        </p>
      )}
      <div className="chips">
        {['Tất cả', ...new Set(quizzes.map(q => q.category))].map(s => (
          <button key={s} className={cat === s ? 'chosen' : ''} onClick={() => setCat(s)}>
            {s}
          </button>
        ))}
      </div>
      <div className="tile-grid">
        {quizzes
          .filter(q => cat === 'Tất cả' || q.category === cat)
          .map(q => (
            <article className={'tile' + (expired(q) ? ' is-expired' : '')} key={q.id}>
              <BookOpenCheck className="mb-4" />
              <DeadlineBadge deadline={q.deadline} />
              {q.mode === 'test' && (
                <span className="kind">
                  <ShieldCheck size={12} />
                  Khóa tab · có đồng hồ
                </span>
              )}
              <small>
                {q.level} · {q.category}
              </small>
              <h3>{q.title}</h3>
              <p>
                {q.questions.length} câu hỏi &nbsp; · &nbsp; <Clock3 size={13} className="inline" />{' '}
                {q.duration
                  ? `${q.duration} phút (có đồng hồ)`
                  : `${Math.ceil(q.questions.length * 0.8)} phút`}
              </p>
              <button className="btn primary" disabled={expired(q)} onClick={() => start(q)}>
                {expired(q) ? (
                  'Đã hết hạn'
                ) : (
                  <>
                    {q.mode === 'test' ? 'Vào làm bài kiểm tra' : 'Bắt đầu luyện tập'}{' '}
                    <ArrowRight size={15} />
                  </>
                )}
              </button>
            </article>
          ))}
      </div>
    </>
  )
}
