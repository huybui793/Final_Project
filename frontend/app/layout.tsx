import type {Metadata, Viewport} from 'next'
import {cookies} from 'next/headers'
import Link from 'next/link'
import {Navigation} from '@/components/navigation'
import {Brand} from '@/components/brand'
import {Realtime} from '@/components/realtime'
import {SessionWatch} from '@/components/session-watch'
import {getCurrentUser} from '@/lib/api/auth'
import '@fontsource-variable/lora'
import '@fontsource-variable/lora/wght-italic.css'
import '@fontsource/be-vietnam-pro/400.css'
import '@fontsource/be-vietnam-pro/500.css'
import '@fontsource/be-vietnam-pro/600.css'
import '@fontsource-variable/jetbrains-mono'
import './globals.css'
export const metadata: Metadata = {
  title: {default: 'Sử Việt · Lịch sử Việt Nam', template: '%s · Sử Việt'},
  description: 'Khám phá lịch sử Việt Nam qua dòng thời gian, tư liệu, câu chuyện và bài luyện tập.',
  icons: {icon: '/seal.svg'},
}
export const viewport: Viewport = {themeColor: '#1a1a19', width: 'device-width', initialScale: 1}
export default async function RootLayout({children}: {children: React.ReactNode}) {
  const jar = await cookies()
  const theme = jar.get('sv-theme')?.value === 'light' ? 'light' : 'dark'
  const hasSession = !!jar.get('sv-session')
  const user = await getCurrentUser()
  return (
    <html lang="vi" className={theme}>
      <body id="top">
        <Navigation initialTheme={theme} user={user} />
        <SessionWatch active={hasSession} role={user?.role} />
        <Realtime active={!!user} />
        {children}
        <footer>
          <div className="wrap foot">
            <Brand />
            <p>Khám phá lịch sử Việt Nam qua những câu chuyện, con người và dấu mốc.</p>
            <nav>
              <Link href="/">Trang chủ</Link>
              <Link href="/ai">Trợ lý AI</Link>
              <Link href="/timeline">Dòng thời gian</Link>
              <Link href="/library">Thư viện tư liệu</Link>
              <Link href="/about">Về chúng tôi</Link>
            </nav>
            <small>© 2026 Sử Việt</small>
            <a href="#top">Về đầu trang ↑</a>
          </div>
        </footer>
      </body>
    </html>
  )
}
