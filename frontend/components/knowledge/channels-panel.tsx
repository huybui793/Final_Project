'use client'
/** Kênh YouTube tin cậy: ghi chú từ video của các kênh này tự vào kho chung, không cần duyệt từng video. */
import {useCallback, useEffect, useState} from 'react'
import {Trash2} from 'lucide-react'
import {getChannels, removeChannel} from '@/lib/api/knowledge'
import type {TrustedChannel} from '@/lib/types'

export function ChannelsPanel() {
  const [channels, setChannels] = useState<TrustedChannel[]>([])
  const [message, setMessage] = useState('')

  const load = useCallback(async () => {
    const r = await getChannels()
    if (r.error) setMessage(r.error)
    setChannels(r.data ?? [])
  }, [])

  useEffect(() => {
    load()
  }, [load])

  async function remove(c: TrustedChannel) {
    if (!confirm(`Bỏ "${c.title || c.channel_id}" khỏi danh sách kênh tin cậy?`)) return
    const r = await removeChannel(c.channel_id)
    setMessage(r.error || 'Đã bỏ kênh. Video mới của kênh này sẽ cần giáo viên duyệt.')
    load()
  }

  return (
    <>
      <p className="muted">
        Chỉ nên thêm kênh của cơ quan, bảo tàng, nhà xuất bản hoặc giáo viên uy tín. Thêm kênh bằng nút "Tin
        cậy kênh này" khi xem một ghi chú video ở tab Duyệt ghi chú video. Ghi chú đã có trong kho không bị
        ảnh hưởng khi bỏ kênh.
      </p>
      {message && <p className="ad-msg">{message}</p>}
      {channels.length === 0 ? (
        <p className="empty">Chưa có kênh tin cậy nào.</p>
      ) : (
        <table className="ad-table">
          <thead>
            <tr>
              <th>Kênh</th>
              <th>Thêm lúc</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {channels.map(c => (
              <tr key={c.channel_id}>
                <td>
                  <a
                    href={'https://www.youtube.com/channel/' + c.channel_id}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {c.title || c.channel_id}
                  </a>
                </td>
                <td>{new Date(c.added_at).toLocaleDateString('vi-VN')}</td>
                <td>
                  <button type="button" aria-label={'Bỏ kênh ' + c.title} onClick={() => remove(c)}>
                    <Trash2 size={15} />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
