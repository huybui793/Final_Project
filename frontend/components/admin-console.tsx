'use client'
import {useState, useTransition} from 'react'
import {useRouter} from 'next/navigation'
import {Check, Lock, Pencil, Trash2, Unlock, X} from 'lucide-react'
import {ExamManager} from '@/components/exam-manager'
import {
  adminCreateUser,
  adminGetExamReport,
  adminRemoveExam,
  adminRemoveUser,
  adminUpdateExam,
  adminUpdateUser,
} from '@/lib/api/admin'
import type {AdminAccount, AdminExam, AdminOverview, ExamReport} from '@/lib/types'
import {AdminStudents} from '@/components/admin-students'
import {AdminAnalytics} from '@/components/admin-analytics'
import {AdminDashboard} from '@/components/admin-dashboard'

const ROLE: Record<string, string> = {student: 'Học sinh', teacher: 'Giáo viên', admin: 'Quản trị'}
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
const fmtD = (s?: string | null) => (s ? new Date(s).toLocaleDateString('vi-VN', {timeZone: TZ}) : '—')
const dm = (s: string) => s.slice(8, 10) + '/' + s.slice(5, 7)
const toInput = (s?: string | null) => {
  if (!s) return ''
  const d = new Date(s)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}
const pctClass = (p: number | null) => (p === null ? '' : p < 50 ? 'low' : p >= 80 ? 'high' : '')

type Msg = {ok: boolean; text: string} | null
type RunFn = (job: () => Promise<{error?: string}>, okText: string, after?: () => void) => void
type Props = {
  meId: string
  overview: AdminOverview | null
  users: AdminAccount[] | null
  exams: AdminExam[] | null
  error: string
}

export function AdminConsole({meId, overview, users, exams, error}: Props) {
  const router = useRouter()
  const [tab, setTab] = useState<'overview' | 'analytics' | 'students' | 'users' | 'exams'>('overview')
  const [pending, start] = useTransition()
  const [msg, setMsg] = useState<Msg>(null)

  const run: RunFn = (job, okText, after) => {
    start(async () => {
      const r = await job()
      if (r.error) {
        setMsg({ok: false, text: r.error})
        return
      }
      setMsg({ok: true, text: okText})
      after?.()
      router.refresh()
    })
  }

  return (
    <>
      <div className="ad-tabs" role="tablist">
        {(
          [
            ['overview', 'Tổng quan'],
            ['analytics', 'Phân tích'],
            ['students', 'Học sinh'],
            ['users', 'Tài khoản'],
            ['exams', 'Bài kiểm tra'],
          ] as const
        ).map(([k, t]) => (
          <button
            key={k}
            role="tab"
            aria-selected={tab === k}
            className={tab === k ? 'on' : ''}
            onClick={() => {
              setTab(k)
              setMsg(null)
            }}
          >
            {t}
          </button>
        ))}
      </div>
      {error && (
        <div className="notice" style={{marginBottom: 16}}>
          Một số dữ liệu chưa tải được: {error}
        </div>
      )}
      {msg && (
        <p role="status" className="ad-msg" style={{color: msg.ok ? 'var(--ink)' : 'var(--rose)'}}>
          {msg.text}
        </p>
      )}
      {tab === 'overview' && <AdminDashboard overview={overview} />}
      {tab === 'users' &&
        (users ? (
          <Users users={users} meId={meId} pending={pending} run={run} setMsg={setMsg} />
        ) : (
          <div className="empty">Chưa tải được danh sách tài khoản.</div>
        ))}
      {tab === 'analytics' && <AdminAnalytics />}
      {tab === 'students' && <AdminStudents />}
      {tab === 'exams' && <ExamManager admin />}
    </>
  )
}

function Stat({label, value, sub}: {label: string; value: number | string; sub: string}) {
  return (
    <div className="result-stat">
      <small>{label}</small>
      <b>{value}</b>
      <p>{sub}</p>
    </div>
  )
}

function Users({
  users,
  meId,
  pending,
  run,
  setMsg,
}: {
  users: AdminAccount[]
  meId: string
  pending: boolean
  run: RunFn
  setMsg: (m: Msg) => void
}) {
  const [q, setQ] = useState('')
  const [role, setRole] = useState('all')
  const [editing, setEditing] = useState<string | null>(null)
  const [draft, setDraft] = useState({name: '', email: '', role: 'student'})
  const [form, setForm] = useState({name: '', email: '', password: '', role: 'teacher'})

  const shown = users.filter(
    u =>
      (role === 'all' || u.role === role) &&
      (u.name + ' ' + u.email + ' ' + u.id).toLowerCase().includes(q.trim().toLowerCase()),
  )
  const count = (r: string) => users.filter(u => u.role === r).length

  function create(e: React.FormEvent) {
    e.preventDefault()
    if (form.password.length < 8) {
      setMsg({ok: false, text: 'Mật khẩu cần ít nhất 8 ký tự.'})
      return
    }
    run(
      () => adminCreateUser({...form, name: form.name.trim(), email: form.email.trim()}),
      'Đã tạo tài khoản.',
      () => setForm({name: '', email: '', password: '', role: 'teacher'}),
    )
  }
  function begin(u: AdminAccount) {
    setEditing(u.id)
    setDraft({name: u.name, email: u.email, role: u.role})
  }
  function save(u: AdminAccount) {
    run(
      () => adminUpdateUser(u.id, {name: draft.name, email: draft.email, role: draft.role}),
      'Đã cập nhật tài khoản.',
      () => setEditing(null),
    )
  }
  function remove(u: AdminAccount) {
    if (
      !window.confirm(
        `Xóa tài khoản ${u.email || u.name}? Kết quả học tập của tài khoản này cũng sẽ bị xóa. Không thể hoàn tác.`,
      )
    )
      return
    run(() => adminRemoveUser(u.id), 'Đã xóa tài khoản.')
  }
  function toggle(u: AdminAccount) {
    if (
      u.is_active &&
      !window.confirm(
        `Khóa tài khoản ${u.email || u.name}? Người này sẽ bị đăng xuất và không đăng nhập lại được.`,
      )
    )
      return
    run(
      () => adminUpdateUser(u.id, {is_active: !u.is_active}),
      u.is_active ? 'Đã khóa tài khoản.' : 'Đã mở khóa tài khoản.',
    )
  }

  return (
    <>
      <div className="ad-stats">
        {(['student', 'teacher', 'admin'] as const).map(r => (
          <Stat
            key={r}
            label={ROLE[r]}
            value={count(r)}
            sub={`${users.filter(u => u.role === r && !u.is_active).length} bị khóa`}
          />
        ))}
        <Stat label="Tổng tài khoản" value={users.length} sub="Tất cả vai trò" />
      </div>

      <form className="tile ad-create" onSubmit={create}>
        <h3>Tạo tài khoản</h3>
        <div className="ad-fields">
          <input
            className="field"
            required
            placeholder="Họ và tên"
            value={form.name}
            onChange={e => setForm({...form, name: e.target.value})}
          />
          <input
            className="field"
            required
            type="email"
            placeholder="Email"
            value={form.email}
            onChange={e => setForm({...form, email: e.target.value})}
          />
          <input
            className="field"
            required
            type="password"
            placeholder="Mật khẩu (từ 8 ký tự)"
            value={form.password}
            onChange={e => setForm({...form, password: e.target.value})}
          />
          <select
            value={form.role}
            onChange={e => setForm({...form, role: e.target.value})}
            aria-label="Vai trò"
          >
            {Object.entries(ROLE).map(([v, t]) => (
              <option key={v} value={v}>
                {t}
              </option>
            ))}
          </select>
          <button className="btn primary" disabled={pending}>
            Tạo
          </button>
        </div>
      </form>

      <div className="toolbar">
        <label className="search-field">
          <input
            placeholder="Tìm theo tên, email hoặc mã tài khoản"
            value={q}
            onChange={e => setQ(e.target.value)}
          />
        </label>
        <div className="chips">
          {[
            ['all', 'Tất cả'],
            ['student', 'Học sinh'],
            ['teacher', 'Giáo viên'],
            ['admin', 'Quản trị'],
          ].map(([v, t]) => (
            <button key={v} type="button" className={role === v ? 'chosen' : ''} onClick={() => setRole(v)}>
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="table-wrap">
        <table className="ad-table">
          <thead>
            <tr>
              <th>Họ tên</th>
              <th>Email</th>
              <th>Vai trò</th>
              <th>Trạng thái</th>
              <th>Bài đã nộp</th>
              <th>Ngày tạo</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {shown.map(u => {
              const self = u.id === meId
              const edit = editing === u.id
              return (
                <tr key={u.id} className={u.is_active ? '' : 'off'}>
                  <td>
                    {edit ? (
                      <input
                        className="field ad-input"
                        value={draft.name}
                        onChange={e => setDraft({...draft, name: e.target.value})}
                      />
                    ) : (
                      <>
                        {u.name}
                        {self && <small className="you"> (bạn)</small>}
                      </>
                    )}
                  </td>
                  <td>
                    {edit ? (
                      <input
                        className="field ad-input"
                        value={draft.email}
                        onChange={e => setDraft({...draft, email: e.target.value})}
                      />
                    ) : (
                      u.email || '—'
                    )}
                  </td>
                  <td>
                    {edit ? (
                      <select
                        value={draft.role}
                        disabled={self}
                        onChange={e => setDraft({...draft, role: e.target.value})}
                      >
                        {Object.entries(ROLE).map(([v, t]) => (
                          <option key={v} value={v}>
                            {t}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <span className={'ad-badge ' + u.role}>{ROLE[u.role]}</span>
                    )}
                  </td>
                  <td>{u.is_active ? 'Hoạt động' : <span className="ad-badge off">Đã khóa</span>}</td>
                  <td>{u.role === 'student' ? u.exams_done : '—'}</td>
                  <td>{fmtD(u.created_at)}</td>
                  <td>
                    <div className="ad-actions">
                      {edit ? (
                        <>
                          <button
                            className="icon-btn"
                            aria-label="Lưu"
                            disabled={pending}
                            onClick={() => save(u)}
                          >
                            <Check size={16} />
                          </button>
                          <button className="icon-btn" aria-label="Hủy" onClick={() => setEditing(null)}>
                            <X size={16} />
                          </button>
                        </>
                      ) : (
                        <>
                          <button
                            className="icon-btn"
                            aria-label={'Sửa ' + u.name}
                            disabled={pending}
                            onClick={() => begin(u)}
                          >
                            <Pencil size={16} />
                          </button>
                          <button
                            className="icon-btn"
                            aria-label={u.is_active ? 'Khóa ' + u.name : 'Mở khóa ' + u.name}
                            disabled={self || pending}
                            onClick={() => toggle(u)}
                          >
                            {u.is_active ? <Lock size={16} /> : <Unlock size={16} />}
                          </button>
                          <button
                            className="icon-btn"
                            aria-label={'Xóa ' + u.name}
                            disabled={self || pending}
                            onClick={() => remove(u)}
                          >
                            <Trash2 size={16} />
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              )
            })}
            {!shown.length && (
              <tr>
                <td colSpan={7} className="empty">
                  Không có tài khoản phù hợp.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </>
  )
}

function Exams({
  exams,
  pending,
  run,
  setMsg,
}: {
  exams: AdminExam[]
  pending: boolean
  run: RunFn
  setMsg: (m: Msg) => void
}) {
  const [editing, setEditing] = useState<string | null>(null)
  const [draft, setDraft] = useState({title: '', deadline: '', duration: ''})
  const [report, setReport] = useState<{
    id: string
    loading?: boolean
    data?: ExamReport
    error?: string
  } | null>(null)

  function begin(e: AdminExam) {
    setEditing(e.id)
    setDraft({title: e.title, deadline: toInput(e.deadline), duration: e.duration ? String(e.duration) : ''})
  }
  function save(e: AdminExam) {
    if (!draft.title.trim()) {
      setMsg({ok: false, text: 'Tên bài kiểm tra không được để trống.'})
      return
    }
    const mins = draft.duration.trim() ? Number(draft.duration) : null
    if (mins !== null && (!Number.isInteger(mins) || mins < 1 || mins > 300)) {
      setMsg({ok: false, text: 'Thời gian làm bài phải là số phút từ 1 đến 300.'})
      return
    }
    run(
      () =>
        adminUpdateExam(e.id, {
          title: draft.title.trim(),
          deadline: draft.deadline ? new Date(draft.deadline).toISOString() : null,
          duration_minutes: mins,
          clear_deadline: !draft.deadline,
          clear_duration: mins === null,
        }),
      'Đã cập nhật bài kiểm tra.',
      () => setEditing(null),
    )
  }
  function remove(e: AdminExam) {
    if (
      !window.confirm(
        `Xóa bài kiểm tra "${e.title}"? Học sinh sẽ không thấy bài này nữa. Không thể hoàn tác.`,
      )
    )
      return
    run(
      () => adminRemoveExam(e.id),
      'Đã xóa bài kiểm tra.',
      () => {
        if (report?.id === e.id) setReport(null)
      },
    )
  }
  async function openReport(id: string) {
    setReport({id, loading: true})
    const r = await adminGetExamReport(id)
    setReport({id, data: r.data, error: r.error})
  }

  return (
    <>
      <div className="table-wrap">
        <table className="ad-table">
          <thead>
            <tr>
              <th>Tên bài</th>
              <th>Người tạo</th>
              <th>Câu</th>
              <th>Hạn nộp</th>
              <th>Làm bài (phút)</th>
              <th>Đã nộp</th>
              <th>Điểm TB</th>
              <th>Hoàn thành</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {exams.map(e => {
              const edit = editing === e.id
              return (
                <tr key={e.id}>
                  <td>
                    {edit ? (
                      <input
                        className="field ad-input"
                        value={draft.title}
                        onChange={ev => setDraft({...draft, title: ev.target.value})}
                      />
                    ) : (
                      e.title
                    )}
                  </td>
                  <td>{e.created_by}</td>
                  <td>{e.question_count}</td>
                  <td>
                    {edit ? (
                      <input
                        className="field ad-input"
                        type="datetime-local"
                        value={draft.deadline}
                        onChange={ev => setDraft({...draft, deadline: ev.target.value})}
                      />
                    ) : e.deadline ? (
                      fmtDT(e.deadline)
                    ) : (
                      'Không giới hạn'
                    )}
                  </td>
                  <td>
                    {edit ? (
                      <input
                        className="field ad-input"
                        type="number"
                        min={1}
                        max={300}
                        style={{minWidth: 80}}
                        value={draft.duration}
                        onChange={ev => setDraft({...draft, duration: ev.target.value})}
                      />
                    ) : (
                      (e.duration ?? '—')
                    )}
                  </td>
                  <td>{e.submitted}</td>
                  <td className={'ad-pct ' + pctClass(e.avg_percent)}>
                    {e.avg_percent === null ? '—' : e.avg_percent + '%'}
                  </td>
                  <td>{e.completion}%</td>
                  <td>
                    <div className="ad-actions">
                      {edit ? (
                        <>
                          <button
                            className="icon-btn"
                            aria-label="Lưu"
                            disabled={pending}
                            onClick={() => save(e)}
                          >
                            <Check size={16} />
                          </button>
                          <button className="icon-btn" aria-label="Hủy" onClick={() => setEditing(null)}>
                            <X size={16} />
                          </button>
                        </>
                      ) : (
                        <>
                          <button className="btn sm" onClick={() => openReport(e.id)}>
                            Kết quả
                          </button>
                          <button
                            className="icon-btn"
                            aria-label={'Sửa ' + e.title}
                            disabled={pending}
                            onClick={() => begin(e)}
                          >
                            <Pencil size={16} />
                          </button>
                          <button
                            className="icon-btn"
                            aria-label={'Xóa ' + e.title}
                            disabled={pending}
                            onClick={() => remove(e)}
                          >
                            <Trash2 size={16} />
                          </button>
                        </>
                      )}
                    </div>
                  </td>
                </tr>
              )
            })}
            {!exams.length && (
              <tr>
                <td colSpan={9} className="empty">
                  Chưa có bài kiểm tra nào.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {report && (
        <div className="tile" style={{marginTop: 18}}>
          {report.loading ? (
            <p>Đang tải kết quả…</p>
          ) : report.error ? (
            <p role="alert" style={{color: 'var(--rose)'}}>
              {report.error}
            </p>
          ) : (
            report.data && (
              <>
                <div className="section-row">
                  <h3>Kết quả: {report.data.title}</h3>
                  <button className="btn sm" onClick={() => setReport(null)}>
                    Đóng
                  </button>
                </div>
                <p>
                  {report.data.submitted.length} học sinh đã nộp · {report.data.missing.length} chưa nộp
                </p>
                {report.data.submitted.length > 0 && (
                  <div className="table-wrap" style={{marginTop: 12}}>
                    <table className="ad-table">
                      <thead>
                        <tr>
                          <th>Học sinh</th>
                          <th>Email</th>
                          <th>Điểm</th>
                          <th>Tỷ lệ</th>
                          <th>Nộp lúc</th>
                        </tr>
                      </thead>
                      <tbody>
                        {report.data.submitted.map(s => (
                          <tr key={s.id}>
                            <td>{s.name}</td>
                            <td>{s.email || '—'}</td>
                            <td>
                              {s.score}/{s.total}
                            </td>
                            <td className={'ad-pct ' + pctClass(s.percent)}>{s.percent}%</td>
                            <td>{fmtDT(s.date)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                {report.data.missing.length > 0 && (
                  <>
                    <h3 style={{fontSize: 18, marginTop: 18}}>Chưa nộp bài ({report.data.missing.length})</h3>
                    <p>{report.data.missing.map(m => m.name).join(', ')}</p>
                  </>
                )}
              </>
            )
          )}
        </div>
      )}
    </>
  )
}
