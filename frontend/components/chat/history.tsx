'use client'
/** Danh sách các cuộc trò chuyện trước (chỉ hiện khi đã đăng nhập). */
import {MessageSquarePlus, Trash2} from 'lucide-react'
import type {ChatSummary} from '@/lib/types'

/** Ngày dạng 29/11/2026; bỏ trống nếu không đọc được (dữ liệu cũ). */
function formatDate(value?: string) {
  const date = value ? new Date(value) : null
  return date && !Number.isNaN(date.getTime()) ? date.toLocaleDateString('vi-VN') : ''
}

type Props = {
  chats: ChatSummary[]
  activeId: string | null
  onOpen: (chatId: string) => void
  onNew: () => void
  onDelete: (chatId: string) => void
}

export function ChatHistory({chats, activeId, onOpen, onNew, onDelete}: Props) {
  return (
    <aside className="chat-history" aria-label="Lịch sử trò chuyện">
      <button type="button" className="btn" onClick={onNew}>
        <MessageSquarePlus size={16} /> Cuộc trò chuyện mới
      </button>
      {chats.length === 0 && <small className="muted">Chưa có cuộc trò chuyện nào.</small>}
      <ul>
        {chats.map(c => (
          <li key={c.chat_id} className={c.chat_id === activeId ? 'current' : ''}>
            <button type="button" className="chat-open" onClick={() => onOpen(c.chat_id)} title={c.title}>
              <span>{c.title}</span>
              <small>{formatDate(c.updated_at)}</small>
            </button>
            <button
              type="button"
              className="chat-delete"
              aria-label={'Xóa cuộc trò chuyện ' + c.title}
              onClick={() => onDelete(c.chat_id)}
            >
              <Trash2 size={14} />
            </button>
          </li>
        ))}
      </ul>
    </aside>
  )
}
