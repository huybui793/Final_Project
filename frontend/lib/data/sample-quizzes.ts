/**
 * Bài luyện tập mẫu, sinh từ các sự kiện nổi bật (catalog.ts) và chấm ngay trên máy chủ Next.js.
 * Bài do giáo viên giao thì khác: đề lấy từ backend và backend chấm.
 */
import type {Question, Quiz} from '../types'
import {HIGHLIGHT_EVENTS as EVENTS} from './catalog'

/** Đưa đáp án đúng về vị trí `slot` bằng cách xoay vòng danh sách (để đáp án không luôn ở ô A). */
function placeAnswer(correct: string, wrong: string[], slot: number): {options: string[]; answer: number} {
  const options = [correct, ...wrong]
  const shift = slot % options.length
  const rotated = [...options.slice(options.length - shift), ...options.slice(0, options.length - shift)]
  return {options: rotated, answer: shift}
}

/** "Sự kiện X diễn ra vào năm nào?" với 3 năm gây nhiễu gần đúng. */
const yearQuestions: Question[] = EVENTS.slice(0, 10).map((e, i) => {
  const {options, answer} = placeAnswer(String(e.year), [e.year - 10, e.year + 2, e.year + 10].map(String), i)
  return {title: `${e.title} diễn ra vào năm nào?`, options, answer, explanation: e.description}
})

const DYNASTIES = ['Nhà Lý', 'Nhà Trần', 'Nhà Lê', 'Nhà Nguyễn']

/** "Sự kiện X gắn với thời kỳ nào?" (chỉ chọn các sự kiện thuộc 4 triều đại trên). */
const dynastyQuestions: Question[] = [10, 11, 12, 14, 16].map(i => ({
  title: `${EVENTS[i].title} gắn với thời kỳ nào?`,
  options: DYNASTIES,
  answer: DYNASTIES.indexOf(EVENTS[i].period),
  explanation: EVENTS[i].description,
}))

/** Đúng/Sai: câu chẵn ghi đúng năm, câu lẻ ghi lệch 1 năm. */
const trueFalseQuestions: Question[] = EVENTS.slice(0, 5).map((e, i) => ({
  title: `${e.title} diễn ra năm ${e.year + (i % 2)}.`,
  options: ['Đúng', 'Sai'],
  answer: i % 2,
  explanation: e.description,
}))

export const SAMPLE_QUIZZES: Quiz[] = [
  {
    id: 'moc-son',
    title: 'Những dấu mốc lịch sử',
    category: 'Trắc nghiệm',
    level: 'Cơ bản',
    questions: yearQuestions,
  },
  {
    id: 'vuong-trieu',
    title: 'Các vương triều Đại Việt',
    category: 'Theo thời kỳ',
    level: 'Trung bình',
    questions: dynastyQuestions,
  },
  {
    id: 'dung-sai',
    title: 'Nhận diện sự kiện',
    category: 'Đúng / Sai',
    level: 'Cơ bản',
    questions: trueFalseQuestions,
  },
]
