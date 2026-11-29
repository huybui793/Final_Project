'use server'
/**
 * Giáo viên quản lý kho tri thức:
 *   - tài liệu PDF trong kho chung (nguồn chính, ưu tiên hơn video),
 *   - câu hỏi học sinh hỏi mà tài liệu chưa có (để bổ sung tài liệu),
 *   - duyệt / sửa / từ chối / tạo lại ghi chú do AI tạo từ video YouTube,
 *   - kênh YouTube tin cậy (video của kênh này tự vào kho chung).
 */
import {attempt} from '../server/http'
import type {
  GapSummary,
  NoteStatus,
  SharedDocument,
  TrustedChannel,
  VideoNote,
  VideoNoteDetail,
} from '../types'

const manage = (path: string) => '/api/manage' + path
const id = (value: string) => encodeURIComponent(value)

// ---------------------------------------------------------------- tài liệu kho chung
// Tải lên dùng route /api/documents của Next.js (xem components/documents/use-documents.ts):
// tài liệu giáo viên/admin tải tự vào kho chung.
export async function getSharedDocuments() {
  return attempt<SharedDocument[]>(manage('/documents'))
}

export async function deleteSharedDocument(fileHash: string) {
  return attempt<{ok: boolean}>(manage('/documents/' + id(fileHash)), {method: 'DELETE'})
}

// ---------------------------------------------------------------- câu hỏi chưa có tài liệu
export async function getGaps(includeResolved = false) {
  return attempt<GapSummary>(manage('/gaps' + (includeResolved ? '?include_resolved=true' : '')))
}

export async function resolveGapTopic(topic: string) {
  return attempt<{resolved: number}>(manage('/gaps/resolve'), {method: 'POST', body: {topic}})
}

// ---------------------------------------------------------------- ghi chú video
export async function getVideoQueue(status: NoteStatus = 'pending') {
  return attempt<VideoNote[]>(manage('/videos?status=' + status))
}

export async function getVideoDetail(videoId: string) {
  return attempt<VideoNoteDetail>(manage('/videos/' + id(videoId)))
}

/** pointsText: chỉ gửi khi giáo viên đã sửa ghi chú (backend nạp lại bản đã sửa). */
export async function approveVideo(videoId: string, pointsText?: string) {
  return attempt<VideoNote>(manage('/videos/' + id(videoId) + '/approve'), {
    method: 'POST',
    body: pointsText === undefined ? {} : {points_text: pointsText},
    timeout: 120000, // sửa ghi chú -> phải nhúng lại, có thể lâu
  })
}

export async function rejectVideo(videoId: string, reason: string) {
  return attempt<VideoNote>(manage('/videos/' + id(videoId) + '/reject'), {method: 'POST', body: {reason}})
}

export async function regenerateVideo(videoId: string) {
  return attempt<VideoNote>(manage('/videos/' + id(videoId) + '/regenerate'), {method: 'POST'})
}

// ---------------------------------------------------------------- kênh tin cậy
export async function getChannels() {
  return attempt<TrustedChannel[]>(manage('/channels'))
}

export async function addChannel(channelId: string, title: string) {
  return attempt<{ok: boolean}>(manage('/channels'), {method: 'POST', body: {channel_id: channelId, title}})
}

export async function removeChannel(channelId: string) {
  return attempt<{ok: boolean}>(manage('/channels/' + id(channelId)), {method: 'DELETE'})
}
