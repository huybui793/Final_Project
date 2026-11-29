import {cookies} from 'next/headers'
import {getCurrentUser} from '@/lib/api/auth'

export const maxDuration = 120
const API = process.env.API_URL || 'http://127.0.0.1:8000'

export async function POST(req: Request) {
  const user = await getCurrentUser()
  if (!user || (user.role !== 'teacher' && user.role !== 'admin'))
    return Response.json({detail: 'Không có quyền truy cập.'}, {status: 403})
  const t = (await cookies()).get('sv-session')?.value
  if (!t) return Response.json({detail: 'Cần đăng nhập.'}, {status: 401})

  const form = await req.formData()
  const res = await fetch(API + '/api/teacher/exams/generate', {
    method: 'POST',
    headers: {Authorization: 'Bearer ' + t},
    body: form,
    signal: AbortSignal.timeout(115000),
  }).catch(() => null)
  if (!res)
    return Response.json({detail: 'Không kết nối được máy chủ hoặc AI phản hồi quá lâu.'}, {status: 502})
  return new Response(res.body, {status: res.status, headers: {'Content-Type': 'application/json'}})
}
