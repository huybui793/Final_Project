import Home from '@/components/home'
import {TeacherHome} from '@/components/teacher-home'
import {getCurrentUser} from '@/lib/api/auth'

export default async function Page() {
  const user = await getCurrentUser()
  return user && (user.role === 'teacher' || user.role === 'admin') ? <TeacherHome user={user} /> : <Home />
}
