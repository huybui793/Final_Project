import {requireTeacher} from '@/lib/guard'

export default async function TeacherLayout({children}: {children: React.ReactNode}) {
  await requireTeacher()
  return <div className="wrap inner-page">{children}</div>
}
