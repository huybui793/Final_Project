import Link from 'next/link'
import {ExamManager} from '@/components/exam-manager'

export const metadata = {title: 'Bài đã đăng'}

export default function TeacherTests() {
  return (
    <>
      <span className="eyebrow">Giáo viên</span>
      <h1>Bài đã đăng</h1>
      <p>Xem, chỉnh sửa và xóa các bài kiểm tra bạn đã giao cho học sinh.</p>
      <Link href="/teacher/create" className="btn primary" style={{marginTop: 20, width: 'fit-content'}}>
        Tạo bài kiểm tra mới
      </Link>
      <div style={{marginTop: 24}}>
        <ExamManager />
      </div>
    </>
  )
}
