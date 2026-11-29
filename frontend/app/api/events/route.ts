/**
 * Chuyển tiếp luồng thông báo thời gian thực (Server-Sent Events) từ backend tới trình duyệt.
 * Trình duyệt không gọi thẳng backend được (token nằm trong cookie httpOnly), nên route này
 * đọc cookie, mở GET /api/events ở backend rồi chuyển nguyên luồng dữ liệu về.
 */
import {cookies} from 'next/headers'
import {API_URL, SESSION_COOKIE} from '@/lib/server/http'

export const runtime = 'nodejs'
export const dynamic = 'force-dynamic'

export async function GET(req: Request) {
  const token = (await cookies()).get(SESSION_COOKIE)?.value
  if (!token) return new Response('Chưa đăng nhập', {status: 401})

  const upstream = await fetch(API_URL + '/api/events', {
    headers: {Authorization: 'Bearer ' + token, Accept: 'text/event-stream'},
    signal: req.signal, // trình duyệt đóng trang -> đóng luôn kết nối tới backend
    cache: 'no-store',
  }).catch(() => null)
  if (!upstream?.ok || !upstream.body)
    return new Response('Không kết nối được máy chủ', {status: upstream?.status ?? 502})

  return new Response(upstream.body, {
    headers: {
      'Content-Type': 'text/event-stream; charset=utf-8',
      'Cache-Control': 'no-cache, no-transform',
      'X-Accel-Buffering': 'no',
      Connection: 'keep-alive',
    },
  })
}
