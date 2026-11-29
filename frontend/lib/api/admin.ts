'use server'
/** Trang quản trị (chỉ admin). Mọi hàm trả {data} hoặc {error} để giao diện tự hiển thị lỗi. */
import {attempt} from '../server/http'
import type {
  AdminAccount,
  AdminAnalytics,
  AdminExam,
  AdminInsights,
  AdminOverview,
  AdminStudent,
  ExamReport,
  StudentDetail,
} from '../types'

const admin = (path: string) => '/api/admin' + path
const id = (value: string) => encodeURIComponent(value)

export async function adminGetOverview() {
  return attempt<AdminOverview>(admin('/overview'))
}

// ---------------------------------------------------------------- tài khoản
export async function adminGetUsers() {
  return attempt<AdminAccount[]>(admin('/users'))
}

export async function adminCreateUser(body: {name: string; email: string; password: string; role: string}) {
  return attempt<{ok: boolean}>(admin('/users'), {method: 'POST', body})
}

export async function adminUpdateUser(
  userId: string,
  body: {name?: string; email?: string; role?: string; is_active?: boolean},
) {
  return attempt<{ok: boolean}>(admin('/users/' + id(userId)), {method: 'PATCH', body})
}

export async function adminRemoveUser(userId: string) {
  return attempt<{ok: boolean}>(admin('/users/' + id(userId)), {method: 'DELETE'})
}

// ---------------------------------------------------------------- bài kiểm tra
export async function adminGetExams() {
  return attempt<AdminExam[]>(admin('/exams'))
}

export async function adminUpdateExam(
  examId: string,
  body: {
    title?: string
    deadline?: string | null
    duration_minutes?: number | null
    clear_deadline?: boolean
    clear_duration?: boolean
  },
) {
  return attempt<{ok: boolean}>(admin('/exams/' + id(examId)), {method: 'PATCH', body})
}

export async function adminRemoveExam(examId: string) {
  return attempt<{ok: boolean}>(admin('/exams/' + id(examId)), {method: 'DELETE'})
}

export async function adminGetExamReport(examId: string) {
  return attempt<ExamReport>(admin('/exams/' + id(examId) + '/results'))
}

// ---------------------------------------------------------------- học sinh, phân tích
export async function adminGetStudents() {
  return attempt<AdminStudent[]>(admin('/students'))
}

export async function adminGetStudent(userId: string) {
  return attempt<StudentDetail>(admin('/students/' + id(userId)))
}

export async function adminGetInsights() {
  return attempt<AdminInsights>(admin('/insights'))
}

export async function adminGetAnalytics(examId: string) {
  return attempt<AdminAnalytics>(admin('/analytics' + (examId ? '?exam_id=' + id(examId) : '')))
}
