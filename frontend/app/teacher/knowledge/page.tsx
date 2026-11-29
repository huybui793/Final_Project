import {KnowledgeConsole} from '@/components/knowledge/knowledge-console'

export const metadata = {title: 'Kho tri thức'}

export default function KnowledgePage() {
  return (
    <>
      <span className="eyebrow">Giáo viên</span>
      <h1>Kho tri thức</h1>
      <p>
        Bổ sung tài liệu cho trợ lý AI, xem những câu hỏi tài liệu chưa trả lời được, duyệt ghi chú AI tạo từ video học
        sinh đã học và quản lý kênh YouTube tin cậy.
      </p>
      <KnowledgeConsole />
    </>
  )
}
