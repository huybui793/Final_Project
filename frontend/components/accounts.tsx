'use client'
import {useState} from 'react'
import Link from 'next/link'
import {useRouter} from 'next/navigation'
import {Eye, EyeOff} from 'lucide-react'
import {login, register as signUp} from '@/lib/api/auth'
import {Brand} from './brand'
export function AccountForm({register}: {register: boolean}) {
  const [visible, setVisible] = useState(false),
    [password, setPassword] = useState(''),
    [confirm, setConfirm] = useState(''),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false)
  const router = useRouter()
  const req = [
    ['Ít nhất 8 ký tự', password.length >= 8],
    ['Có 1 chữ hoa', /[A-Z]/.test(password)],
    ['Có 1 chữ thường', /[a-z]/.test(password)],
    ['Có 1 chữ số', /\d/.test(password)],
    ['Mật khẩu khớp', !!password && password === confirm],
  ] as const
  return (
    <main className="wrap inner-page">
      <div className="auth">
        <Brand />
        <div className="tile">
          <h2>{register ? 'Tạo tài khoản Sử Việt' : 'Chào mừng trở lại'}</h2>
          <p>
            {register ? 'Bắt đầu hành trình khám phá lịch sử Việt Nam' : 'Đăng nhập vào tài khoản của bạn'}
          </p>
          <form
            className="mt-5"
            noValidate
            onSubmit={async e => {
              e.preventDefault()
              if (busy) return
              const f = new FormData(e.currentTarget)
              if (register && !String(f.get('name')).trim()) return setError('Vui lòng nhập họ và tên')
              if (!f.get('email') || !password) return setError('Vui lòng nhập đầy đủ email và mật khẩu')
              if (!/^\S+@\S+\.\S+$/.test(String(f.get('email'))))
                return setError('Email không đúng định dạng')
              if (register && req.some(([, v]) => !v))
                return setError('Vui lòng kiểm tra các yêu cầu mật khẩu')
              setError('')
              setBusy(true)
              try {
                const r = register
                  ? await signUp(String(f.get('name')).trim(), String(f.get('email')), password)
                  : await login(String(f.get('email')), password)
                if (r.error) return setError(r.error)
                router.push('/')
                router.refresh()
              } catch {
                setError('Không kết nối được máy chủ. Vui lòng thử lại sau.')
              } finally {
                setBusy(false)
              }
            }}
          >
            {register && (
              <label>
                Họ và tên
                <input className="field" name="name" autoComplete="name" />
              </label>
            )}
            <label>
              Email
              <input
                className="field"
                type="email"
                name="email"
                autoComplete="email"
                placeholder="ten@example.com"
              />
            </label>
            <label>
              Mật khẩu
              <span className="password">
                <input
                  className="field"
                  type={visible ? 'text' : 'password'}
                  autoComplete={register ? 'new-password' : 'current-password'}
                  placeholder="Nhập mật khẩu"
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                />
                <button
                  type="button"
                  aria-label={visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                  onClick={() => setVisible(!visible)}
                >
                  {visible ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </span>
            </label>
            {register && (
              <>
                <label>
                  Nhập lại mật khẩu
                  <input
                    className="field"
                    type={visible ? 'text' : 'password'}
                    autoComplete="new-password"
                    value={confirm}
                    onChange={e => setConfirm(e.target.value)}
                  />
                </label>
                <ul className="checklist">
                  {req.map(([s, v]) => (
                    <li className={v ? 'ok' : ''} key={s}>
                      {v ? '✓' : '○'} {s}
                    </li>
                  ))}
                </ul>
              </>
            )}
            {error && (
              <p role="alert" className="notice">
                {error}
              </p>
            )}
            <button className="btn primary" disabled={busy}>
              {busy ? 'Đang xử lý…' : register ? 'Tạo tài khoản' : 'Đăng nhập'}
            </button>
            {!register && (
              <>
                <small className="text-center">Hoặc tiếp tục với</small>
                {['Apple', 'Google'].map(s => (
                  <button type="button" disabled className="btn" key={s}>
                    Đăng nhập với {s} · Sắp có
                  </button>
                ))}
              </>
            )}
            <p className="muted">
              {register ? 'Đã có tài khoản? ' : 'Chưa có tài khoản? '}
              <Link href={register ? '/login' : '/register'}>{register ? 'Đăng nhập' : 'Đăng ký'}</Link>
            </p>
          </form>
        </div>
        <p className="muted mt-3">
          Bạn vẫn có thể khám phá dòng thời gian, thư viện và luyện tập với tư cách khách. Đăng nhập để dùng
          trợ lý AI và lưu kết quả học tập.
        </p>
      </div>
    </main>
  )
}
