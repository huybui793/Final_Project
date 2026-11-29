'use client'
import {useEffect, useRef, useState} from 'react'
import Link from 'next/link'
import useSWR from 'swr'
import {Bell, BookOpenCheck, Clock3} from 'lucide-react'
import {getAssignments} from '@/lib/api/quizzes'
import type {Assignment} from '@/lib/types'

const DAY = 86400000
type Kind = 'soon' | 'todo' | 'overdue'
type Item = {a: Assignment; kind: Kind; end: number | null; isNew: boolean}
const keyOf = (i: Item) => `${i.a.id}:${i.kind}`

const fmtDate = (ms: number) =>
  new Date(ms).toLocaleString('vi-VN', {
    timeZone: 'Asia/Ho_Chi_Minh',
    hour: '2-digit',
    minute: '2-digit',
    day: '2-digit',
    month: '2-digit',
  })

function remain(ms: number) {
  const m = Math.max(1, Math.floor(ms / 60000))
  if (m < 60) return `${m} phút`
  const h = Math.floor(m / 60)
  if (h < 24) return `${h} giờ ${m % 60} phút`
  return `${Math.floor(h / 24)} ngày ${h % 24} giờ`
}

function build(list: Assignment[], now: number): Item[] {
  const items: Item[] = []
  for (const a of list) {
    if (a.done) continue
    const end = a.deadline ? Date.parse(a.deadline) : NaN
    const hasEnd = !Number.isNaN(end)
    const created = a.created_at ? Date.parse(a.created_at) : NaN
    const isNew = !Number.isNaN(created) && now - created < 3 * DAY
    if (hasEnd && end <= now) {
      if (now - end < 7 * DAY) items.push({a, kind: 'overdue', end, isNew})
    } else if (hasEnd && end - now <= DAY) {
      items.push({a, kind: 'soon', end, isNew})
    } else {
      items.push({a, kind: 'todo', end: hasEnd ? end : null, isNew})
    }
  }
  const rank: Record<Kind, number> = {soon: 0, todo: 1, overdue: 2}
  const key = (i: Item) => (i.kind === 'overdue' ? -(i.end ?? 0) : (i.end ?? Infinity))
  return items.sort((x, y) => rank[x.kind] - rank[y.kind] || (key(x) < key(y) ? -1 : key(x) > key(y) ? 1 : 0))
}

export function NotificationBell({uid}: {uid?: string}) {
  const {data, mutate} = useSWR('assignments', () => getAssignments(), {refreshInterval: 60000})
  const list = data?.items ?? []
  const failed = data?.error
  const [open, setOpen] = useState(false)
  const [now, setNow] = useState(0)
  const [seen, setSeen] = useState<Set<string> | null>(null)
  const box = useRef<HTMLDivElement>(null)
  const storeKey = 'sv-notif-seen:' + (uid || '')

  useEffect(() => {
    setNow(Date.now())
    const id = setInterval(() => setNow(Date.now()), 30000)
    return () => clearInterval(id)
  }, [])

  useEffect(() => {
    try {
      setSeen(new Set(JSON.parse(localStorage.getItem(storeKey) || '[]')))
    } catch {
      setSeen(new Set())
    }
  }, [storeKey])

  useEffect(() => {
    if (!open) return
    const click = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false)
    }
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', click)
    document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('mousedown', click)
      document.removeEventListener('keydown', key)
    }
  }, [open])

  const items = now ? build(list, now) : []
  const active = items.filter(i => i.kind !== 'overdue').length
  const unseen = seen ? items.filter(i => !seen.has(keyOf(i))) : []
  const hasNew = unseen.length > 0
  const urgent = unseen.some(i => i.kind === 'soon')
  const unseenKeys = unseen.map(keyOf).join('|')

  // Đang mở chuông thì coi như đã xem tất cả
  useEffect(() => {
    if (!open || !seen || !unseenKeys) return
    const next = new Set(seen)
    unseenKeys.split('|').forEach(k => next.add(k))
    setSeen(next)
    try {
      localStorage.setItem(storeKey, JSON.stringify([...next].slice(-200)))
    } catch {}
  }, [open, unseenKeys, seen, storeKey])

  function toggle() {
    if (!open) mutate()
    setOpen(!open)
  }

  return (
    <div className="notif" ref={box}>
      <button
        className="notif-btn"
        aria-label={'Thông báo' + (hasNew ? ', có thông báo mới' : '')}
        aria-expanded={open}
        onClick={toggle}
      >
        <Bell size={18} />
        {hasNew && !open && <span className={'notif-dot' + (urgent ? ' urgent' : '')} aria-hidden="true" />}
      </button>
      {open && (
        <div className="notif-panel" role="dialog" aria-label="Thông báo bài kiểm tra">
          <div className="notif-head">
            <b>Thông báo</b>
            <small>{active ? `${active} bài cần làm` : 'Không có bài cần làm'}</small>
          </div>
          {items.length === 0 ? (
            <p className="notif-empty">
              {failed ? `Không tải được thông báo. ${failed}` : 'Bạn đã hoàn thành mọi bài được giao.'}
            </p>
          ) : (
            <ul className="notif-list">
              {items.map(it => {
                const {a, kind, end, isNew} = it
                return (
                  <li key={a.id}>
                    <Link href="/practice" className={'notif-item ' + kind} onClick={() => setOpen(false)}>
                      <span className="notif-ico">
                        {kind === 'todo' ? <BookOpenCheck size={16} /> : <Clock3 size={16} />}
                      </span>
                      <span className="notif-text">
                        <b>
                          {kind === 'soon'
                            ? 'Sắp đến hạn'
                            : kind === 'overdue'
                              ? 'Đã hết hạn'
                              : isNew
                                ? 'Bài mới'
                                : 'Chưa làm'}
                        </b>
                        <span className="notif-title">{a.title}</span>
                        <small>
                          {kind === 'soon' &&
                            end !== null &&
                            `Còn ${remain(end - now)} · hạn ${fmtDate(end)}`}
                          {kind === 'overdue' &&
                            end !== null &&
                            `Hạn nộp ${fmtDate(end)} · bạn chưa làm bài này`}
                          {kind === 'todo' &&
                            (end !== null
                              ? `Hạn nộp ${fmtDate(end)} · còn ${remain(end - now)}`
                              : 'Không giới hạn thời gian')}
                          {a.duration ? ` · ${a.duration} phút` : ''}
                        </small>
                      </span>
                    </Link>
                  </li>
                )
              })}
            </ul>
          )}
          <Link href="/practice" className="notif-foot" onClick={() => setOpen(false)}>
            Đến trang luyện tập →
          </Link>
        </div>
      )}
    </div>
  )
}
