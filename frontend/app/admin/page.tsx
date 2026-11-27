import {adminGetExams,adminGetOverview,adminGetUsers,getCurrentUser} from '@/lib/api'
import {AdminConsole} from '@/components/admin-console'

export const metadata={title:'Quản trị'}

export default async function AdminPage(){
  const [me,ov,us,ex]=await Promise.all([getCurrentUser(),adminGetOverview(),adminGetUsers(),adminGetExams()])
  return <>
    <span className="eyebrow">Quản trị</span>
    <h1>Trang quản trị</h1>
    <p>Quản lý tài khoản, bài kiểm tra và theo dõi kết quả học tập.</p>
    <AdminConsole
      meId={me?.id??''}
      overview={ov.data??null}
      users={us.data??null}
      exams={ex.data??null}
      error={ov.error||us.error||ex.error||''}
    />
  </>
}