import Link from 'next/link'

export const metadata = {title: 'Không tìm thấy trang'}

export default function NotFound() {
  return (
    <main className="wrap inner-page">
      <span className="eyebrow">
        <i className="rule" />
        404
      </span>
      <h1>Không tìm thấy trang</h1>
      <p>Đường dẫn này không tồn tại hoặc đã được di chuyển.</p>
      <div className="actions">
        <Link className="btn primary" href="/">
          Về trang chủ
        </Link>
        <Link className="btn" href="/timeline">
          Dòng thời gian
        </Link>
      </div>
    </main>
  )
}
