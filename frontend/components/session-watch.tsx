'use client'
import {useEffect, useRef, useState} from 'react'
import {useRouter} from 'next/navigation'
import {X} from 'lucide-react'
import {checkSession} from '@/lib/api'
import type {Profile} from '@/lib/types'

const CHECK_EVERY_MS = 20000

/**
 * Theo dõi phiên đăng nhập khi người dùng đang mở trang.
 *
 * Backend kiểm tra tài khoản ở MỖI request, nên khi admin khóa tài khoản thì mọi thao tác
 * đều bị từ chối ngay. Component này giúp giao diện phản ứng theo: định kỳ (và mỗi khi
 * quay lại tab) hỏi backend; nếu phiên không còn hợp lệ thì đăng xuất, chuyển về trang
 * đăng nhập và báo lý do. Nếu vai trò bị đổi thì tải lại menu cho đúng quyền mới.
 */
export function SessionWatch({active, role}: {active: boolean; role?: Profile['role']}) {
  const router = useRouter()
  const [ended, setEnded] = useState(false)
  const busy = useRef(false)

  useEffect(() => {
    if (!active) return
    let stopped = false

    async function check() {
      if (busy.current || stopped || document.visibilityState === 'hidden') return
      busy.current = true
      try {
        const s = await checkSession()
        if (stopped) return
        if (s.status === 'invalid') {
          stopped = true
          setEnded(true)
          router.replace('/login')
          router.refresh()
        } else if (s.status === 'ok' && s.role !== role) {
          router.refresh()
        }
      } finally {
        busy.current = false
      }
    }

    check()
    const timer = setInterval(check, CHECK_EVERY_MS)
    window.addEventListener('focus', check)
    document.addEventListener('visibilitychange', check)
    return () => {
      stopped = true
      clearInterval(timer)
      window.removeEventListener('focus', check)
      document.removeEventListener('visibilitychange', check)
    }
  }, [active, role, router])

  if (!ended) return null
  return (
    <div className="session-notice" role="alert">
      <p>Phiên đăng nhập đã kết thúc: tài khoản của bạn đã bị khóa, bị xóa hoặc đã hết hạn. Vui lòng đăng nhập lại hoặc liên hệ quản trị viên.</p>
      <button aria-label="Đóng thông báo" onClick={() => setEnded(false)}><X size={16}/></button>
    </div>
  )
}
