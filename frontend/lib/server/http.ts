/**
 * Lớp gọi API Python dùng chung, CHỈ chạy trên máy chủ Next.js.
 *
 * Trình duyệt không bao giờ gọi thẳng backend Python: token đăng nhập nằm trong cookie
 * httpOnly `sv-session`, các server action trong lib/api/* đọc cookie rồi gọi backend.
 * File này không có 'use server' vì nó export cả class và hằng số (không phải server action).
 */
import {cookies} from 'next/headers'

export const API_URL = process.env.API_URL || 'http://127.0.0.1:8000'
export const SESSION_COOKIE = 'sv-session'
export const OFFLINE = 'Không kết nối được máy chủ. Vui lòng thử lại sau.'

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
  }
}

/** Kết quả của các thao tác mà giao diện cần biết lỗi để hiển thị. */
export type Outcome<T> = {data?: T; error?: string}

export async function getToken(): Promise<string | undefined> {
  return (await cookies()).get(SESSION_COOKIE)?.value
}

type CallOptions = {method?: string; body?: unknown; token?: string; timeout?: number}

/** Gọi backend; lỗi HTTP -> ApiError mang thông báo `detail` của backend. */
export async function call<T>(path: string, o: CallOptions = {}): Promise<T> {
  const res = await fetch(API_URL + path, {
    method: o.method || 'GET',
    cache: 'no-store',
    signal: AbortSignal.timeout(o.timeout ?? 10000),
    headers: {
      ...(o.body !== undefined ? {'Content-Type': 'application/json'} : {}),
      ...(o.token ? {Authorization: 'Bearer ' + o.token} : {}),
    },
    body: o.body !== undefined ? JSON.stringify(o.body) : undefined,
  })
  if (!res.ok) {
    const e = await res.json().catch(() => null)
    throw new ApiError(res.status, typeof e?.detail === 'string' ? e.detail : 'Yêu cầu không hợp lệ.')
  }
  return res.json()
}

export function errorMessage(e: unknown): string {
  return e instanceof ApiError ? e.message : OFFLINE
}

/** Gọi backend với token của người dùng hiện tại; trả {data} hoặc {error} thay vì ném lỗi. */
export async function attempt<T>(path: string, o: Omit<CallOptions, 'token'> = {}): Promise<Outcome<T>> {
  const token = await getToken()
  if (!token) return {error: 'Cần đăng nhập'}
  try {
    return {data: await call<T>(path, {...o, token})}
  } catch (e) {
    return {error: errorMessage(e)}
  }
}

/** Như call() nhưng tự gắn token; chưa đăng nhập thì ném lỗi. */
export async function authed<T>(path: string, o: Omit<CallOptions, 'token'> = {}): Promise<T> {
  const token = await getToken()
  if (!token) throw new ApiError(401, 'Cần đăng nhập')
  return call<T>(path, {...o, token})
}
