'use server'
/**
 * Trợ lý AI: hỏi đáp nhiều lượt (theo chat_id), lịch sử trò chuyện, câu hỏi gợi ý,
 * "học từ video" và trạng thái nạp tài liệu PDF.
 */
import {attempt, authed, getToken} from '../server/http'
import type {ChatReply, ChatSummary, DocJob, StoredMessage, VideoNote} from '../types'

const DEFAULT_SUGGESTIONS = [
  'Đảng Cộng sản Việt Nam ra đời trong hoàn cảnh nào?',
  'Ý nghĩa của Cách mạng tháng Tám năm 1945 là gì?',
  'Tóm tắt chiến dịch Điện Biên Phủ.',
  'Đường lối Đổi mới năm 1986 có nội dung chính gì?',
]
const ANSWER_TIMEOUT_MS = 90000 // trả lời có thể mất lâu: viết lại câu hỏi + tìm kiếm + sinh câu trả lời

/** Câu hỏi gợi ý: ưu tiên giai đoạn học sinh hay sai (backend), hoặc bộ mặc định. */
export async function getSuggestions(): Promise<string[]> {
  if (!(await getToken())) return DEFAULT_SUGGESTIONS
  try {
    const list = await authed<string[]>('/api/chat/suggestions')
    return list.length ? list : DEFAULT_SUGGESTIONS
  } catch {
    return DEFAULT_SUGGESTIONS
  }
}

/** Gửi câu hỏi. chatId=null: bắt đầu cuộc trò chuyện mới (backend trả chat_id mới). */
export async function sendChat(message: string, chatId: string | null) {
  if (!(await getToken())) return {error: 'Vui lòng đăng nhập để trò chuyện với trợ lý lịch sử.'}
  return attempt<ChatReply>('/api/chat', {
    method: 'POST',
    body: {message: message.slice(0, 2000), ...(chatId ? {chat_id: chatId} : {})},
    timeout: ANSWER_TIMEOUT_MS,
  })
}

export async function listChats(): Promise<ChatSummary[]> {
  if (!(await getToken())) return []
  const r = await attempt<ChatSummary[]>('/api/chats')
  return r.data ?? []
}

export async function getChat(chatId: string) {
  return attempt<{chat_id: string; title: string; messages: StoredMessage[]}>(
    '/api/chats/' + encodeURIComponent(chatId),
  )
}

export async function deleteChat(chatId: string) {
  return attempt<{ok: boolean}>('/api/chats/' + encodeURIComponent(chatId), {method: 'DELETE'})
}

/** "Học từ video này": tạo ghi chú từ video trợ lý đã gợi ý (chạy nền, hỏi lại bằng getVideoNote). */
export async function learnVideo(videoId: string) {
  return attempt<VideoNote>('/api/videos/' + encodeURIComponent(videoId) + '/learn', {method: 'POST'})
}

export async function getVideoNote(videoId: string) {
  return attempt<VideoNote>('/api/videos/' + encodeURIComponent(videoId))
}

export async function getDocumentStatus(jobId: string) {
  return authed<DocJob>('/api/documents/' + encodeURIComponent(jobId))
}
