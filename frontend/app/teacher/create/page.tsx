import {ExamBuilder} from '@/components/exam-builder'

export const metadata = {title: 'Tạo bài kiểm tra'}

export default function CreateTest() {
  return (
    <>
      <span className="eyebrow">Giáo viên</span>
      <h1>Tạo bài kiểm tra</h1>
      <p>Tải tài liệu lên, AI sẽ soạn câu hỏi để bạn xem lại trước khi đăng.</p>
      <div style={{marginTop: 24}}>
        <ExamBuilder />
      </div>
    </>
  )
}
