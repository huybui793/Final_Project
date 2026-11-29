'use server'
/** Giáo viên: giao bài, xem bài đã giao, sửa/xóa bài (admin quản lý được mọi bài). */
import {attempt, authed} from '../server/http'
import type {ExamDetail, ManagedExam, Question, TeacherExam} from '../types'

export async function teacherPublishExam(
  title: string,
  questions: Question[],
  deadline: string | null,
  duration: number | null,
  mode: 'test' | 'practice' = 'practice',
): Promise<{error?: string}> {
  const r = await attempt('/api/teacher/exams', {
    method: 'POST',
    body: {title, questions, deadline, duration_minutes: duration, mode},
  })
  return r.error ? {error: r.error} : {}
}

export async function teacherListExams(): Promise<TeacherExam[]> {
  return authed<TeacherExam[]>('/api/teacher/exams')
}

const manage = (path = '') => '/api/manage/exams' + path

export async function manageListExams() {
  return attempt<ManagedExam[]>(manage())
}

export async function manageGetExam(id: string) {
  return attempt<ExamDetail>(manage('/' + encodeURIComponent(id)))
}

export async function manageSaveExam(
  id: string,
  body: {title: string; deadline: string | null; duration_minutes: number | null; questions: Question[]},
) {
  return attempt<{ok: boolean}>(manage('/' + encodeURIComponent(id)), {method: 'PUT', body})
}

export async function manageDeleteExam(id: string) {
  return attempt<{ok: boolean}>(manage('/' + encodeURIComponent(id)), {method: 'DELETE'})
}
