'use client'
/**
 * Trang trợ lý AI.
 *
 *   ChatHistory   (trái)  các cuộc trò chuyện cũ, mở lại / xóa / tạo mới
 *   Message[]     (giữa)  hỏi - đáp; câu trả lời kèm nguồn, video, mốc thời gian
 *   Composer      (dưới)  ô câu hỏi + đính kèm PDF (useDocuments)
 *
 * Nhớ ngữ cảnh: tin nhắn đầu tiên tạo cuộc trò chuyện mới, backend trả `chat_id`;
 * các câu sau gửi kèm `chat_id` để trợ lý hiểu câu hỏi nối tiếp ("ông ấy", "sự kiện đó").
 */
import {useEffect, useRef, useState} from 'react'
import {ArrowUp, Paperclip, Sparkles} from 'lucide-react'
import {deleteChat, getChat, listChats, sendChat} from '@/lib/api/chat'
import type {ChatReply, ChatSummary, StoredMessage} from '@/lib/types'
import {DocumentList} from '@/components/documents/document-list'
import {ChatHistory} from './history'
import {Message, type Turn} from './message'
import {MAX_DOCS, MAX_MB, useDocuments} from '@/components/documents/use-documents'

const UNVERIFIED_MARK = 'chưa được giáo viên kiểm duyệt' // backend thêm vào tên nguồn chưa duyệt

function replyToTurn(reply: ChatReply, question: string): Turn {
  return {
    role: 'assistant',
    text: reply.answer,
    sources: reply.sources,
    videos: reply.videos,
    unverified: reply.unverified,
    timeHint: reply.time_hint,
    question,
  }
}

/** Tin nhắn đã lưu (mở lại cuộc trò chuyện cũ) -> Turn. */
function storedToTurns(messages: StoredMessage[]): Turn[] {
  return messages.map((m, i) => ({
    role: m.role,
    text: m.content,
    sources: m.sources,
    videos: m.videos,
    unverified: m.sources?.some(s => s.includes(UNVERIFIED_MARK)),
    question: m.role === 'assistant' ? messages[i - 1]?.content : undefined,
  }))
}

type Props = {suggestions: string[]; signedIn: boolean; initialQuestion?: string}

export function Chat({suggestions, signedIn, initialQuestion = ''}: Props) {
  const [turns, setTurns] = useState<Turn[]>([])
  const [chatId, setChatId] = useState<string | null>(null)
  const [chats, setChats] = useState<ChatSummary[]>([])
  const [text, setText] = useState(initialQuestion)
  const [busy, setBusy] = useState(false)
  const [status, setStatus] = useState('')
  const end = useRef<HTMLDivElement>(null)
  const picker = useRef<HTMLInputElement>(null)
  const documents = useDocuments(setStatus)
  const locked = busy || documents.indexing

  const refreshChats = () => listChats().then(setChats)
  useEffect(() => {
    if (signedIn) refreshChats()
  }, [signedIn])

  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView({block: 'nearest'})
  }, [turns])

  async function send(question: string) {
    question = question.trim()
    if (locked || !question) return
    setBusy(true)
    setText('')
    setStatus('')
    setTurns(v => [...v, {role: 'user', text: question}])
    const r = await sendChat(question, chatId)
    setBusy(false)
    if (!r.data) {
      setTurns(v => v.slice(0, -1))
      setText(question)
      setStatus(r.error || 'Không thể nhận câu trả lời. Vui lòng gửi lại.')
      return
    }
    setTurns(v => [...v, replyToTurn(r.data!, question)])
    if (r.data.chat_id && r.data.chat_id !== chatId) {
      setChatId(r.data.chat_id)
      refreshChats()
    }
  }

  async function openChat(id: string) {
    if (busy) return
    const r = await getChat(id)
    if (!r.data) return setStatus(r.error || 'Không mở được cuộc trò chuyện.')
    setChatId(id)
    setTurns(storedToTurns(r.data.messages))
    setStatus('')
  }

  function newChat() {
    setChatId(null)
    setTurns([])
    setStatus('')
  }

  async function removeChat(id: string) {
    if (!confirm('Xóa cuộc trò chuyện này?')) return
    const r = await deleteChat(id)
    if (r.error) return setStatus(r.error)
    if (id === chatId) newChat()
    refreshChats()
  }

  async function copy(value: string) {
    try {
      await navigator.clipboard.writeText(value)
      setStatus('Đã sao chép câu trả lời.')
    } catch {
      setStatus('Trình duyệt chưa cho phép sao chép.')
    }
  }

  const shownSuggestions = suggestions
    .filter(s => !turns.some(t => t.text === s))
    .slice(0, turns.length ? 2 : 4)

  return (
    <div className={signedIn ? 'chat-layout' : 'paper'}>
      {signedIn && (
        <ChatHistory
          chats={chats}
          activeId={chatId}
          onOpen={openChat}
          onNew={newChat}
          onDelete={removeChat}
        />
      )}

      <div className="chat-main">
        <div className="chat-list" aria-live="polite">
          {turns.map((t, i) => (
            <Message key={i} turn={t} onCopy={copy} onAsk={send} />
          ))}
          {busy && <p>Trợ lý đang tìm tư liệu…</p>}
          <div ref={end} />
        </div>

        <small>
          <Sparkles size={14} className="inline" /> {turns.length ? 'Tiếp tục khám phá' : 'Gợi ý câu hỏi'}
        </small>
        <div className="suggestions">
          {shownSuggestions.map(s => (
            <button disabled={locked} key={s} onClick={() => send(s)}>
              {s}
            </button>
          ))}
        </div>

        <div className={'doc-drop' + (documents.dragging ? ' over' : '')} {...documents.dropProps}>
          <DocumentList docs={documents.docs} onRemove={documents.removeDoc} />
          <form
            className="composer"
            onSubmit={e => {
              e.preventDefault()
              send(text)
            }}
          >
            <button
              type="button"
              className="btn doc-attach"
              aria-label="Đính kèm tài liệu PDF"
              title={
                documents.docs.length >= MAX_DOCS
                  ? `Tối đa ${MAX_DOCS} tài liệu cùng lúc`
                  : 'Đính kèm tài liệu PDF'
              }
              disabled={documents.docs.length >= MAX_DOCS}
              onClick={() => picker.current?.click()}
            >
              <Paperclip size={19} />
            </button>
            <input
              ref={picker}
              type="file"
              hidden
              multiple
              accept="application/pdf,.pdf"
              onChange={e => {
                documents.addFiles(e.target.files)
                e.target.value = '' // cho phép chọn lại cùng một tệp
              }}
            />
            <textarea
              maxLength={2000}
              rows={2}
              aria-label="Câu hỏi của bạn"
              placeholder={
                documents.indexing
                  ? 'Đang nạp tài liệu, vui lòng chờ xong rồi đặt câu hỏi…'
                  : chatId
                    ? 'Hỏi tiếp, trợ lý nhớ nội dung cuộc trò chuyện này…'
                    : 'Bạn muốn tìm hiểu điều gì về lịch sử Việt Nam?'
              }
              disabled={documents.indexing}
              value={text}
              onChange={e => setText(e.target.value)}
              onPaste={e => {
                if (e.clipboardData.files.length) {
                  e.preventDefault()
                  documents.addFiles(e.clipboardData.files)
                }
              }}
              onKeyDown={e => {
                if (e.nativeEvent.isComposing || e.keyCode === 229) return // đang gõ tiếng Việt (bộ gõ)
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  send(text)
                }
              }}
            />
            <button className="btn primary" aria-label="Gửi câu hỏi" disabled={locked || !text.trim()}>
              <ArrowUp size={20} />
            </button>
          </form>
        </div>

        <p className="muted mt-3">
          Trợ lý trả lời dựa trên tài liệu đã được nạp vào hệ thống; hãy đối chiếu với tài liệu lịch sử. Bạn
          có thể đính kèm PDF (tối đa {MAX_MB} MB): tài liệu bạn tải lên chỉ mình bạn dùng, tài liệu do giáo
          viên tải được dùng chung cho cả lớp.
        </p>
        <p role="status">{status}</p>
      </div>
    </div>
  )
}
