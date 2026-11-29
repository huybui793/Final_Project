'use client'
import Link from 'next/link'

export default function ErrorPage({error, reset}: {error: Error & {digest?: string}; reset: () => void}) {
  return (
    <main className="wrap inner-page" role="alert">
      <span className="eyebrow">
        <i className="rule" />
        LỖI
      </span>
      <h1>Có lỗi xảy ra</h1>
      <p>
        Trang này tạm thời không tải được. Bạn thử lại hoặc quay về trang chủ nhé.
        {error.digest && (
          <>
            <br />
            <small>Mã lỗi: {error.digest}</small>
          </>
        )}
      </p>
      <div className="actions">
        <button className="btn primary" onClick={() => reset()}>
          Thử lại
        </button>
        <Link className="btn" href="/">
          Về trang chủ
        </Link>
      </div>
    </main>
  )
}
