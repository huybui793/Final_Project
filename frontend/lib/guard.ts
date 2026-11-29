import {redirect} from 'next/navigation'
import {getCurrentUser} from '@/lib/api/auth'

export async function requireTeacher() {
  const user = await getCurrentUser()
  if (!user) redirect('/login')
  if (user.role !== 'teacher' && user.role !== 'admin') redirect('/')
  return user
}

export async function requireAdmin() {
  const user = await getCurrentUser()
  if (!user) redirect('/login')
  if (user.role !== 'admin') redirect('/')
  return user
}
