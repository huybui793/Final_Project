/**
 * Một route cho các trang đơn giản: /timeline, /library, /ai, /practice, /results, /atlas, /about,
 * /login, /register. Mỗi trang có một hàm render riêng ở dưới.
 */
import {notFound, redirect} from 'next/navigation'
import Link from 'next/link'
import {AccountForm} from '@/components/accounts'
import {Chat} from '@/components/chat/chat'
import {LibraryHub} from '@/components/library-hub'
import {Practice} from '@/components/practice'
import {Results} from '@/components/results'
import {Timeline} from '@/components/timeline'
import {getCurrentUser} from '@/lib/api/auth'
import {
  getHistoricalFigures,
  getHistoricalLocations,
  getHistoricalPeriods,
  getLibraryResources,
} from '@/lib/api/catalog'
import {getSuggestions} from '@/lib/api/chat'
import {getLearningResults, getProgress, getQuizList} from '@/lib/api/quizzes'

type Search = Record<string, string | undefined>
type Props = {params: Promise<{section: string}>; searchParams: Promise<Search>}

/** [tiêu đề, mô tả] của từng trang. */
const PAGES: Record<string, [string, string]> = {
  timeline: ['Dòng thời gian', 'Theo dấu sự kiện, con người và những thay đổi làm nên Việt Nam.'],
  library: ['Thư viện tư liệu', 'Nhân vật, địa danh, câu chuyện và tư liệu gốc của lịch sử Việt Nam.'],
  ai: ['Trợ lý lịch sử', 'Khám phá lịch sử Việt Nam qua những câu hỏi của bạn.'],
  practice: ['Luyện tập', 'Củng cố kiến thức qua những câu hỏi lịch sử.'],
  results: ['Kết quả học tập', 'Nhìn lại hành trình khám phá và những dấu mốc bạn đã chinh phục.'],
  atlas: ['Hồ sơ lịch sử', 'Con người và vùng đất trong ký ức Việt Nam.'],
  about: ['Về Sử Việt', 'Một không gian học tập dành cho những ai muốn hiểu thêm về Việt Nam.'],
  login: ['Đăng nhập', ''],
  register: ['Đăng ký', ''],
}

export async function generateMetadata({params}: Props) {
  return {title: PAGES[(await params).section]?.[0] || 'Không tìm thấy'}
}

export default async function Page({params, searchParams}: Props) {
  const {section} = await params
  const search = await searchParams
  if (!PAGES[section]) notFound()

  if (section === 'login' || section === 'register') {
    if (await getCurrentUser()) redirect('/')
    return <AccountForm register={section === 'register'} />
  }
  if (section === 'timeline') {
    return (
      <main>
        <Timeline key={JSON.stringify(search)} initialId={search.id} initialPeriod={search.period} />
      </main>
    )
  }

  const [title, description] = PAGES[section]
  const profile = section === 'atlas' ? await findProfile(search.name) : null
  return (
    <main className="wrap inner-page">
      <div className="eyebrow">
        <span className="rule" />
        Sử Việt / Không gian học tập
      </div>
      <h1>{profile?.name || title}</h1>
      <p>{description}</p>
      {await renderSection(section, search, profile)}
    </main>
  )
}

async function findProfile(name?: string) {
  const all = [...(await getHistoricalFigures()), ...(await getHistoricalLocations())]
  return all.find(p => p.name === name) ?? null
}

async function renderSection(
  section: string,
  search: Search,
  profile: {name: string; description: string} | null,
) {
  switch (section) {
    case 'library':
      return (
        <LibraryHub
          key={JSON.stringify(search)}
          initialTab={search.tab}
          initialId={search.id}
          initialPeriod={search.period}
          items={await getLibraryResources()}
          periods={await getHistoricalPeriods()}
        />
      )
    case 'ai':
      return (
        <Chat
          suggestions={await getSuggestions()}
          signedIn={!!(await getCurrentUser())}
          initialQuestion={search.q}
        />
      )
    case 'practice':
      return <Practice quizzes={await getQuizList()} />
    case 'results': {
      const user = await getCurrentUser()
      return <Results rows={await getLearningResults()} account={!!user} progress={await getProgress()} />
    }
    case 'atlas':
      return (
        <article className="tile mt-6">
          <h3>{profile?.name || 'Chưa tìm thấy hồ sơ'}</h3>
          <p>{profile?.description}</p>
          <Link className="btn" href="/timeline">
            Khám phá dòng thời gian
          </Link>
        </article>
      )
    case 'about':
      return (
        <article className="tile mt-6">
          <h3>Lịch sử từ những dấu tích</h3>
          <p>
            Sử Việt kết nối sự kiện, hiện vật và con người trong một kho tư liệu học tập tiếng Việt. Hình ảnh
            được phục dựng để minh họa; nội dung mô phỏng giúp người học khám phá, so sánh và tự kiểm tra kiến
            thức.
          </p>
          <Link className="btn" href="/library">
            Khám phá thư viện →
          </Link>
        </article>
      )
  }
  return null
}
