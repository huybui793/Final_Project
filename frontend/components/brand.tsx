import Link from 'next/link'
export function Seal() {
  return (
    <svg aria-hidden="true" viewBox="0 0 60 60" width="44" height="44" fill="none" stroke="currentColor">
      <circle cx="30" cy="30" r="28" />
      <circle cx="30" cy="30" r="24" />
      <circle cx="30" cy="30" r="20" />
      {Array.from({length: 24}, (_, i) => (
        <path key={i} d="M28 5.5l2-3 2 3" transform={`rotate(${i * 15} 30 30)`} strokeWidth=".8" />
      ))}
      {Array.from({length: 12}, (_, i) => (
        <path
          key={i}
          d="M27.6 20.8 30 11l2.4 9.8L30 24Z"
          transform={`rotate(${i * 30} 30 30)`}
          fill="currentColor"
          strokeWidth=".4"
        />
      ))}
      <circle cx="30" cy="30" r="7" fill="currentColor" />
    </svg>
  )
}
export function Brand() {
  return (
    <Link className="brand" href="/" aria-label="Sử Việt – Trang chủ">
      <Seal />
      <span>
        Sử Việt<small>LỊCH SỬ VIỆT NAM</small>
      </span>
    </Link>
  )
}
