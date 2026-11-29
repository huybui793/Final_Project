'use client'
/** Trang "Kho tri thức" của giáo viên: 4 tab. Tài liệu đứng đầu vì là nguồn chính của trợ lý. */
import {useState} from 'react'
import {ChannelsPanel} from './channels-panel'
import {DocumentsPanel} from './documents-panel'
import {GapsPanel} from './gaps-panel'
import {VideoReview} from './video-review'

const TABS = [
  ['documents', 'Tài liệu'],
  ['gaps', 'Câu hỏi chưa có tài liệu'],
  ['videos', 'Duyệt ghi chú video'],
  ['channels', 'Kênh tin cậy'],
] as const
type Tab = (typeof TABS)[number][0]

export function KnowledgeConsole() {
  const [tab, setTab] = useState<Tab>('documents')
  const [uploadTopic, setUploadTopic] = useState('')

  // Từ tab "Câu hỏi chưa có tài liệu": bấm "Tải tài liệu cho giai đoạn này" -> sang tab Tài liệu, chọn sẵn giai đoạn.
  function uploadFor(topic: string) {
    setUploadTopic(topic)
    setTab('documents')
  }
  return (
    <>
      <div className="ad-tabs" role="tablist">
        {TABS.map(([key, label]) => (
          <button
            key={key}
            role="tab"
            aria-selected={tab === key}
            className={tab === key ? 'on' : ''}
            onClick={() => setTab(key)}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === 'videos' && <VideoReview />}
      {tab === 'documents' && <DocumentsPanel key={uploadTopic} initialTopic={uploadTopic} />}
      {tab === 'gaps' && <GapsPanel onUpload={uploadFor} />}
      {tab === 'channels' && <ChannelsPanel />}
    </>
  )
}
