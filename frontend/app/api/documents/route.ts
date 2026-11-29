import {cookies} from 'next/headers'
import {NextResponse} from 'next/server'

export const runtime = 'nodejs'

const API = process.env.API_URL || 'http://127.0.0.1:8000'
const MAX_BYTES = 20 * 1024 * 1024 // khớp settings.max_pdf_bytes trong backend/config.py

const fail = (detail: string, status: number) => NextResponse.json({detail}, {status})

// Trình duyệt chỉ gọi tới Next.js. Token đăng nhập nằm trong cookie httpOnly nên
// route này đọc cookie rồi chuyển tiếp tệp sang API Python, giống lib/api.ts.
export async function POST(req: Request) {
  const token = (await cookies()).get('sv-session')?.value
  if (!token) return fail('Vui lòng đăng nhập để thêm tài liệu.', 401)

  if (Number(req.headers.get('content-length') || 0) > MAX_BYTES + 1024 * 1024) {
    return fail('Tệp vượt quá 20 MB.', 413)
  }

  let file: FormDataEntryValue | null
  try {
    file = (await req.formData()).get('file')
  } catch {
    return fail('Yêu cầu tải lên không hợp lệ.', 400)
  }
  if (!(file instanceof File)) return fail('Chưa chọn tệp.', 400)
  if (file.size > MAX_BYTES) return fail('Tệp vượt quá 20 MB.', 413)

  const body = new FormData()
  body.append('file', file, file.name)

  try {
    const res = await fetch(API + '/api/documents', {
      method: 'POST',
      headers: {Authorization: 'Bearer ' + token},
      body,
      cache: 'no-store',
      signal: AbortSignal.timeout(120000),
    })
    const data = await res.json().catch(() => null)
    return NextResponse.json(data ?? {detail: 'Máy chủ trả về dữ liệu không hợp lệ.'}, {status: res.status})
  } catch {
    return fail('Không kết nối được máy chủ. Vui lòng thử lại sau.', 502)
  }
}
