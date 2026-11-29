'use server'
/** Đăng nhập, đăng ký, đăng xuất và kiểm tra phiên đăng nhập. */
import {cookies} from 'next/headers'
import {ApiError, SESSION_COOKIE, call, errorMessage, getToken} from '../server/http'
import type {Profile} from '../types'

const THIRTY_DAYS = 30 * 24 * 3600

async function startSession(path: string, body: object): Promise<{error?: string}> {
  try {
    const r = await call<{token: string}>(path, {method: 'POST', body})
    ;(await cookies()).set(SESSION_COOKIE, r.token, {
      httpOnly: true, // JavaScript trên trình duyệt không đọc được token
      sameSite: 'lax',
      secure: process.env.COOKIE_SECURE === 'true',
      path: '/',
      maxAge: THIRTY_DAYS,
    })
    return {}
  } catch (e) {
    return {error: errorMessage(e)}
  }
}

export async function login(email: string, password: string) {
  return startSession('/api/auth/login', {email, password})
}

export async function register(name: string, email: string, password: string) {
  return startSession('/api/auth/register', {name, email, password})
}

export async function logout() {
  ;(await cookies()).delete(SESSION_COOKIE)
}

/** Người dùng hiện tại, hoặc null nếu chưa đăng nhập / phiên không còn hợp lệ / backend tắt. */
export async function getCurrentUser(): Promise<Profile | null> {
  const token = await getToken()
  if (!token) return null
  try {
    return await call<Profile>('/api/me', {token})
  } catch {
    return null
  }
}

// Kiểm tra phiên đăng nhập còn hợp lệ không (tài khoản có thể vừa bị khóa, bị xóa hoặc đổi vai trò).
// - 'invalid': backend trả 401 -> xóa cookie để người dùng thật sự bị đăng xuất.
// - 'unknown': không kết nối được backend -> KHÔNG đăng xuất (tránh văng mọi người khi server khởi động lại).
export type SessionState = {status: 'ok' | 'none' | 'invalid' | 'unknown'; role?: Profile['role']}

export async function checkSession(): Promise<SessionState> {
  const token = await getToken()
  if (!token) return {status: 'none'}
  try {
    const me = await call<Profile>('/api/me', {token})
    return {status: 'ok', role: me.role}
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) {
      ;(await cookies()).delete(SESSION_COOKIE)
      return {status: 'invalid'}
    }
    return {status: 'unknown'}
  }
}
