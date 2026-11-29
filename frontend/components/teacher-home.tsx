import Link from 'next/link'
import {FileUp, ClipboardList, Library, ArrowUpRight} from 'lucide-react'
import type {Profile} from '@/lib/types'

const cards = [
  {
    href: '/teacher/create',
    tag: 'Tạo bài kiểm tra',
    title: 'Từ tài liệu thành đề',
    desc: 'Tải tài liệu PDF lên, AI soạn câu hỏi để bạn chỉnh sửa.',
    Icon: FileUp,
  },
  {
    href: '/teacher',
    tag: 'Bài đã đăng',
    title: 'Quản lý bài kiểm tra',
    desc: 'Xem lại các bài đã giao cho học sinh.',
    Icon: ClipboardList,
  },
  {
    href: '/teacher/knowledge',
    tag: 'Kho tri thức',
    title: 'Duyệt tư liệu từ video',
    desc: 'Duyệt ghi chú AI tạo từ video, xem câu hỏi tài liệu chưa trả lời được.',
    Icon: Library,
  },
]

export function TeacherHome({user}: {user: Profile}) {
  return (
    <>
      <section className="hero-zone">
        <div className="wrap hero" style={{gridTemplateColumns: '1fr'}}>
          <div className="hero-copy">
            <span className="eyebrow">Khu vực giáo viên</span>
            <h1>Soạn và giao bài kiểm tra</h1>
            <p>
              Xin chào {user.name}. Biến tài liệu lịch sử thành bài kiểm tra cho học sinh chỉ trong vài bước.
            </p>
            <div className="actions">
              <Link className="btn primary" href="/teacher/create">
                Tạo bài kiểm tra
                <ArrowUpRight size={16} />
              </Link>
              <Link className="btn" href="/teacher">
                Bài đã đăng
              </Link>
            </div>
          </div>
        </div>
      </section>
      <div className="wrap" style={{marginBottom: 55}}>
        <div className="features">
          {cards.map(({href, tag, title, desc, Icon}) => (
            <Link key={title} href={href}>
              <div className="feature-meta">
                <span className="icon-well">
                  <Icon size={16} />
                </span>
                <small>{tag}</small>
                <ArrowUpRight className="jump" size={16} />
              </div>
              <h3>{title}</h3>
              <p>{desc}</p>
            </Link>
          ))}
        </div>
      </div>
    </>
  )
}
