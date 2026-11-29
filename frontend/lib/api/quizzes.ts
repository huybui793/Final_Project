'use server'
/**
 * Làm bài và kết quả học tập.
 *   - Bài mẫu (id không bắt đầu bằng "exam:"): chấm ngay tại đây.
 *   - Bài giáo viên giao (id "exam:<id>"): đề không kèm đáp án; backend giữ giờ và chấm.
 */
import {cookies} from 'next/headers'
import {SAMPLE_QUIZZES} from '../data/sample-quizzes'
import {attempt, authed, errorMessage, getToken} from '../server/http'
import type {Assignment, Progress, Quiz, Result} from '../types'

const GUEST_RESULTS_COOKIE = 'sv-practice'
const GUEST_RESULTS_KEPT = 8
const examId = (quizId: string) => encodeURIComponent(quizId.slice('exam:'.length))

export async function getQuizList(): Promise<Quiz[]> {
  if (!(await getToken())) return SAMPLE_QUIZZES
  try {
    return [...(await authed<Quiz[]>('/api/quizzes')), ...SAMPLE_QUIZZES]
  } catch (e) {
    console.error('[quizzes]', e)
    return SAMPLE_QUIZZES
  }
}

export async function getQuizById(id: string) {
  return (await getQuizList()).find(q => q.id === id)
}

/** Bắt đầu làm bài. Bài kiểm tra: server ghi giờ bắt đầu và trả số giây còn lại. */
export async function startQuiz(id: string): Promise<{remaining?: number | null; error?: string}> {
  if (!id.startsWith('exam:')) return {remaining: null}
  const r = await attempt<{remaining_seconds: number | null}>(`/api/quizzes/${examId(id)}/start`, {
    method: 'POST',
  })
  return r.error ? {error: r.error} : {remaining: r.data?.remaining_seconds ?? null}
}

export async function submitQuiz(id: string, answers: number[], leaves = 0): Promise<Result> {
  if (id.startsWith('exam:')) {
    return authed<Result>(`/api/quizzes/${examId(id)}/submit`, {method: 'POST', body: {answers, leaves}})
  }

  const quiz = SAMPLE_QUIZZES.find(q => q.id === id)
  if (!quiz || answers.length !== quiz.questions.length) throw Error('Bài làm chưa hoàn chỉnh')
  const items = quiz.questions.map((q, i) => ({
    question: q.title,
    correct: answers[i] === q.answer,
    answer_text: q.options[q.answer ?? 0] ?? '', // giúp backend xếp câu vào đúng giai đoạn lịch sử
  }))
  const result: Result = {
    title: quiz.title,
    score: items.filter(x => x.correct).length,
    total: answers.length,
    date: new Date().toISOString(),
  }

  if (await getToken()) {
    // Gửi kèm đúng/sai từng câu để tính chủ đề yếu.
    await authed('/api/results', {method: 'POST', body: {...result, items}})
    return result
  }
  // Khách chưa đăng nhập: lưu tạm vài kết quả gần nhất trong cookie.
  const previous = await getLearningResults()
  ;(await cookies()).set(
    GUEST_RESULTS_COOKIE,
    JSON.stringify([result, ...previous].slice(0, GUEST_RESULTS_KEPT)),
    {
      httpOnly: true,
      sameSite: 'lax',
      maxAge: 30 * 24 * 3600,
    },
  )
  return result
}

function isResult(x: unknown): x is Result {
  const r = x as Result
  return (
    typeof r?.score === 'number' &&
    typeof r?.total === 'number' &&
    typeof r?.title === 'string' &&
    typeof r?.date === 'string'
  )
}

/** Kết quả gần đây: theo tài khoản nếu đã đăng nhập, ngược lại lấy từ cookie (có thể rỗng). */
export async function getLearningResults(): Promise<Result[]> {
  if (await getToken()) {
    try {
      return await authed<Result[]>('/api/results')
    } catch {
      return []
    }
  }
  try {
    const raw = JSON.parse((await cookies()).get(GUEST_RESULTS_COOKIE)?.value || '[]')
    return Array.isArray(raw) ? raw.filter(isResult).slice(0, GUEST_RESULTS_KEPT) : []
  } catch {
    return []
  }
}

/** Bài giáo viên giao + đã làm chưa (chuông thông báo). */
export async function getAssignments(): Promise<{items: Assignment[]; error?: string}> {
  if (!(await getToken())) return {items: []}
  try {
    return {items: await authed<Assignment[]>('/api/assignments')}
  } catch (e) {
    console.error('[assignments]', e)
    return {items: [], error: errorMessage(e)}
  }
}

/** Tỉ lệ đúng theo giai đoạn lịch sử + chủ đề yếu + câu hỏi gợi ý. Null nếu chưa đăng nhập. */
export async function getProgress(): Promise<Progress | null> {
  if (!(await getToken())) return null
  const r = await attempt<Progress>('/api/me/progress')
  return r.data ?? null
}
