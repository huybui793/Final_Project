'use client'
import Link from 'next/link'

import {usePathname, useRouter} from 'next/navigation'
import {useState, useEffect, useRef} from 'react'
import useSWR from 'swr'
import {Search, Sun, Moon, Menu, X, ChevronDown, ArrowUpRight, UserRound} from 'lucide-react'
import {logout} from '@/lib/api/auth'
import {searchHistory} from '@/lib/api/catalog'
import type {Profile} from '@/lib/types'
import {Brand} from './brand'
import {NotificationBell} from './notification-bell'
export const links = [
  ['/', 'Trang chủ'],
  ['/ai', 'Trợ lý AI'],
  ['/timeline', 'Dòng thời gian'],
  ['/library', 'Thư viện tư liệu'],
  ['/practice', 'Luyện tập'],
  ['/results', 'Kết quả học tập'],
]
export const teacherLinks = [
  ['/', 'Trang chủ'],
  ['/teacher/create', 'Tạo bài kiểm tra'],
  ['/teacher', 'Bài đã đăng'],
  ['/teacher/knowledge', 'Kho tri thức'],
  ['/timeline', 'Dòng thời gian'],
  ['/library', 'Thư viện tư liệu'],
]
export const adminLinks = [...teacherLinks, ['/admin', 'Quản trị']]
export function Navigation({initialTheme, user}: {initialTheme: string; user: Profile | null}) {
  const path = usePathname(),
    router = useRouter()
  const nav = user?.role === 'admin' ? adminLinks : user?.role === 'teacher' ? teacherLinks : links
  const [theme, setTheme] = useState(initialTheme),
    [menu, setMenu] = useState(false),
    [acct, setAcct] = useState(false),
    [open, setOpen] = useState(false),
    [q, setQ] = useState(''),
    [sel, setSel] = useState(0)
  const dialog = useRef<HTMLDialogElement>(null)
  const {data: hits = [], isLoading, error} = useSWR(open ? ['search', q] : null, ([, s]) => searchHistory(s))
  async function signOut() {
    setAcct(false)
    setMenu(false)
    await logout()
    router.push('/')
    router.refresh()
  }
  function search() {
    setOpen(true)
    setQ('')
    setSel(0)
    dialog.current?.showModal()
  }
  function close() {
    dialog.current?.close()
    setOpen(false)
  }
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes((e.target as HTMLElement).tagName)) {
        e.preventDefault()
        search()
      }
      if (e.key === 'Escape') {
        setMenu(false)
        setAcct(false)
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [])
  function switchTheme() {
    const t = theme === 'dark' ? 'light' : 'dark'
    setTheme(t)
    document.documentElement.className = t
    document.cookie = `sv-theme=${t}; Path=/; Max-Age=31536000; SameSite=Lax`
  }
  return (
    <>
      <header className="mast">
        <div className="mast-inner">
          <Brand />
          <nav className="desktop-nav">
            {nav.map(([url, title]) => (
              <Link className={path === url ? 'active' : ''} key={url} href={url}>
                {title}
              </Link>
            ))}
          </nav>
          <div className="utilities">
            <button className="search-key" onClick={search} aria-label="Tìm kiếm">
              <Search size={18} />
              <kbd>/</kbd>
            </button>
            {user?.role === 'student' && <NotificationBell uid={user.id} />}
            <div className="account">
              <button
                className="account-btn"
                aria-label="Tài khoản"
                aria-expanded={acct}
                onClick={() => setAcct(!acct)}
              >
                <span className="avatar">
                  <UserRound size={15} />
                </span>
                <span>{user?.name || 'Bạn đọc'}</span>
                <ChevronDown size={12} />
              </button>
              {acct && (
                <div className="account-menu">
                  {user ? (
                    <>
                      <small>
                        {{student: 'HỌC VIÊN', teacher: 'GIÁO VIÊN', admin: 'QUẢN TRỊ'}[user.role]}
                      </small>
                      {nav === teacherLinks ? (
                        <Link href="/teacher" onClick={() => setAcct(false)}>
                          Bài đã đăng
                        </Link>
                      ) : (
                        <Link href="/results" onClick={() => setAcct(false)}>
                          Kết quả học tập
                        </Link>
                      )}
                      <button onClick={signOut}>Đăng xuất</button>
                    </>
                  ) : (
                    <>
                      <small>KHÁCH THAM QUAN</small>
                      <Link href="/login" onClick={() => setAcct(false)}>
                        Đăng nhập
                      </Link>
                      <Link href="/register" onClick={() => setAcct(false)}>
                        Tạo tài khoản
                      </Link>
                    </>
                  )}
                </div>
              )}
            </div>
            <button aria-label="Chuyển giao diện" className="icon-btn" onClick={switchTheme}>
              {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <button
              className="mobile-toggle"
              aria-label="Mở điều hướng"
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X /> : <Menu />}
            </button>
          </div>
        </div>
        {menu && (
          <nav className="mobile-nav">
            {[
              ...nav,
              ...(user
                ? []
                : [
                    ['/login', 'Đăng nhập'],
                    ['/register', 'Tạo tài khoản'],
                  ]),
            ].map(([u, t]) => (
              <Link key={u} href={u} onClick={() => setMenu(false)}>
                {t}
              </Link>
            ))}
            {user && <button onClick={signOut}>Đăng xuất</button>}
          </nav>
        )}
      </header>
      <dialog
        ref={dialog}
        aria-labelledby="search-title"
        onClose={() => setOpen(false)}
        onClick={e => {
          if (e.target === dialog.current) close()
        }}
      >
        <div className="modal-inner">
          <div className="section-row">
            <h3 id="search-title">Bạn muốn tìm điều gì?</h3>
            <button aria-label="Đóng tìm kiếm" onClick={close}>
              <X />
            </button>
          </div>
          <div className="search-field">
            <Search size={17} />
            <input
              autoFocus
              value={q}
              aria-label="Tìm trong kho sử"
              placeholder="Tìm sự kiện, nhân vật, địa danh, tư liệu..."
              onChange={e => {
                setQ(e.target.value)
                setSel(0)
              }}
              onKeyDown={e => {
                if (e.nativeEvent.isComposing || e.keyCode === 229) return
                if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
                  e.preventDefault()
                  setSel(v => Math.max(0, Math.min(hits.length - 1, v + (e.key === 'ArrowDown' ? 1 : -1))))
                }
                if (e.key === 'Enter' && hits[sel]) {
                  router.push(hits[sel].href)
                  close()
                }
              }}
            />
          </div>
          <div className="hits">
            {isLoading
              ? 'Đang tìm kiếm…'
              : error
                ? 'Chưa thể tải kết quả.'
                : hits.length
                  ? hits.map((h, i) => (
                      <Link
                        key={h.href + h.title}
                        className={sel === i ? 'selected' : ''}
                        href={h.href}
                        onClick={close}
                      >
                        <span>
                          <small>{h.category}</small>
                          {h.title}
                        </span>
                        <ArrowUpRight size={15} />
                      </Link>
                    ))
                  : 'Không tìm thấy kết quả phù hợp.'}
          </div>
          <small>↑ ↓ Chọn kết quả &nbsp; · &nbsp; Enter để mở &nbsp; · &nbsp; Esc để đóng</small>
        </div>
      </dialog>
    </>
  )
}
