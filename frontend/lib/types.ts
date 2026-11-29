export interface Period {
  id: string
  title: string
  date: string
  image: string
}
export interface Entry extends Period {
  period: string
  category: string
  description: string
  year: number
  source: string
  related?: string[]
}
export interface SearchHit {
  title: string
  category: string
  href: string
}
export interface Question {
  title: string
  options: string[]
  answer: number
  explanation: string
}
// Bài kiểm tra giáo viên giao (id 'exam:…') không kèm đáp án: server chấm và trả `review` sau khi nộp.
export interface PlayQuestion {
  title: string
  options: string[]
  answer?: number
  explanation?: string
}
export interface Quiz {
  id: string
  title: string
  category: string
  level: string
  questions: PlayQuestion[]
  deadline?: string | null
  duration?: number | null
  mode?: 'test' | 'practice'
}
export interface ReviewItem {
  picked: number
  correct: boolean
  correct_answer: number
  explanation: string
}
export interface Result {
  title: string
  score: number
  total: number
  date: string
  review?: ReviewItem[]
}
export interface Person {
  name: string
  description: string
}
export interface Profile {
  id: string
  name: string
  role: 'student' | 'teacher' | 'admin'
}
export interface DocJob {
  id: string
  name: string
  status: 'queued' | 'processing' | 'done' | 'duplicate' | 'error'
  pages: number | null
  eta_seconds: number | null
  error: string | null
}
export type TeacherExam = {
  id: string | number
  title: string
  question_count: number
  created_at?: string
  deadline?: string | null
  duration_minutes?: number | null
  mode?: 'test' | 'practice'
}

export interface Assignment {
  id: string
  quiz_id: string
  title: string
  question_count: number
  created_at: string | null
  deadline: string | null
  duration: number | null
  mode?: 'test' | 'practice'
  done: boolean
}
export interface AdminAccount {
  id: string
  name: string
  email: string
  role: 'student' | 'teacher' | 'admin'
  is_active: boolean
  created_at: string | null
  exams_done: number
}
export interface AdminExam {
  id: string
  title: string
  created_by: string
  created_at: string | null
  question_count: number
  deadline: string | null
  duration: number | null
  submitted: number
  avg_percent: number | null
  completion: number
}
export interface AdminOverview {
  users: {student: number; teacher: number; admin: number}
  exams: {total: number; open: number; closed: number}
  submissions: number
  participating: number
  not_started: number
  avg_percent: number | null
  distribution: {label: string; count: number}[]
  daily: {date: string; count: number}[]
  top: {name: string; avg_percent: number; exams_done: number}[]
  struggling: {name: string; avg_percent: number; exams_done: number}[]
  exams_brief: {
    id: string
    title: string
    submitted: number
    avg_percent: number | null
    completion: number
  }[]
  recent: {student: string; exam: string; percent: number; date: string}[]
}
export interface ExamReport {
  title: string
  question_count: number
  submitted: {
    id: string
    name: string
    email: string
    score: number
    total: number
    percent: number
    date: string
  }[]
  missing: {id: string; name: string; email: string}[]
}
export interface AdminStudent {
  study_days: number
  id: string
  name: string
  email: string
  is_active: boolean
  done: number
  pending: number
  missed: number
  avg_percent: number | null
  last_submit: string | null
}
export interface StudentDetail {
  study_days: number
  streak: number
  attempts: number
  first_activity: string | null
  last_activity: string | null
  distribution: HistBucket[]
  activity: {date: string; count: number}[]
  trend: {title: string; percent: number; date: string}[]
  id: string
  name: string
  email: string
  is_active: boolean
  avg_percent: number | null
  done: {id: string; title: string; score: number; total: number; percent: number; date: string}[]
  pending: {id: string; title: string; deadline: string | null}[]
  missed: {id: string; title: string; deadline: string | null}[]
  topics?: TopicStat[] // tỉ lệ đúng theo giai đoạn lịch sử
  weak_topics?: TopicStat[]
}
export interface AdminInsights {
  students: number
  completion_rate: number | null
  missed_total: number
  caught_up: number
  closing_soon: {id: string; title: string; deadline: string; submitted: number; missing: number}[]
  most_missed: {id: string; name: string; missed: number}[]
  low_scorers: {id: string; name: string; avg_percent: number}[]
  never_started: {id: string; name: string}[]
  hardest: {title: string; avg_percent: number} | null
}
export interface HistBucket {
  label: string
  count: number
  low?: boolean
  high?: boolean
}
export interface AdminAnalytics {
  exams: {id: string; title: string}[]
  scope: {
    count: number
    avg: number | null
    median: number | null
    min: number | null
    max: number | null
    pass_rate: number | null
  }
  distribution: HistBucket[]
  study_days: {buckets: HistBucket[]; avg: number | null; students: number}
  daily_active: {date: string; count: number}[]
}
export interface ManagedExam {
  id: string
  title: string
  owner: string
  created_at: string | null
  question_count: number
  deadline: string | null
  duration: number | null
  mode?: 'test' | 'practice'
  leaves_total?: number
  leaves_students?: number
  submitted: number
  avg_percent: number | null
}
export interface ExamDetail {
  id: string
  title: string
  deadline: string | null
  duration: number | null
  mode?: 'test' | 'practice'
  submitted: number
  skipped: number
  questions: Question[]
}

// ---------------------------------------------------------------- cá nhân hóa
export interface TopicStat {
  topic: string
  total: number
  correct: number
  percent: number
}
export interface Progress {
  topics: TopicStat[]
  weak_topics: TopicStat[]
  suggestions: string[]
  answered: number
}

// ---------------------------------------------------------------- trợ lý AI
export type NoteStatus = 'processing' | 'pending' | 'approved' | 'rejected' | 'failed'
export interface ChatVideo {
  title: string
  url: string
  video_id?: string | null
  channel_title?: string
  duration_seconds?: number | null
  note_status?: NoteStatus | null
}
export interface TimeHint {
  years?: number[]
  ranges?: [number, number][]
}
export interface ChatReply {
  answer: string
  sources: string[]
  videos: ChatVideo[]
  kind: 'rag' | 'videos' | 'off_topic' | 'error'
  unverified: boolean
  chat_id: string | null
  time_hint: TimeHint | null
}
export interface ChatSummary {
  chat_id: string
  title: string
  updated_at: string
}
export interface StoredMessage {
  role: 'user' | 'assistant'
  content: string
  sources?: string[]
  videos?: ChatVideo[]
  timestamp?: string
}
export interface VideoNote {
  video_id: string
  url: string
  title: string
  channel_title?: string
  status: NoteStatus
  topic?: string | null
  summary?: string
  points?: {time: string; text: string}[]
  request_count?: number
  review_note?: string
  error?: string | null
  updated_at?: string
}

// ---------------------------------------------------------------- kho tri thức (giáo viên)
export interface GapQuestion {
  question: string
  count: number
  last_asked: string
}
export interface GapTopic {
  topic: string
  count: number
  students: number
  last_asked: string
  questions: GapQuestion[]
}
export interface GapSummary {
  total: number
  topics: GapTopic[]
}
export interface VideoNoteDetail extends VideoNote {
  points_text: string
  channel_id?: string | null
  channel_trusted: boolean
  reviewed_by?: string | null
  reviewed_at?: string | null
}
export interface TrustedChannel {
  channel_id: string
  title: string
  added_by: string
  added_at: string
}
export interface SharedDocument {
  id: string
  name: string
  pages: number | null
  indexed_at: string
  uploaded_by: string
}
