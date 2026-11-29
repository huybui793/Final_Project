'use server'
/** Nội dung biên soạn sẵn (không gọi backend): thời kỳ, sự kiện, tư liệu, tìm kiếm nhanh. */
import {ERAS, FEATURED_PEOPLE, FEATURED_PLACES, HIGHLIGHT_EVENTS, LIBRARY_ITEMS} from '../data/catalog'
import {LIBRARY} from '../data/library-data'
import {PEOPLE, PLACES, STORIES} from '../data/library-hub-data'
import {EVENTS as TIMELINE_EVENTS} from '../data/timeline-data'
import type {SearchHit} from '../types'

/** Bỏ dấu + chữ thường để tìm được cả khi gõ không dấu ("bach dang" khớp "Bạch Đằng"). */
const fold = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/đ/g, 'd')

export async function getHistoricalPeriods() {
  return ERAS
}

export async function getHistoricalEvents() {
  return HIGHLIGHT_EVENTS
}

export async function getHistoricalEventById(id: string) {
  return HIGHLIGHT_EVENTS.find(e => e.id === id)
}

export async function getHistoricalFigures() {
  return FEATURED_PEOPLE
}

export async function getHistoricalLocations() {
  return FEATURED_PLACES
}

export async function getLibraryResources() {
  return LIBRARY_ITEMS
}

/** [số sự kiện, số nhân vật, số địa danh + tư liệu] cho dòng thống kê trên trang chủ. */
export async function getArchiveStats() {
  return [TIMELINE_EVENTS.length, PEOPLE.length, PLACES.length + LIBRARY.length]
}

/** Tìm nhanh (phím "/") trên mọi nội dung: sự kiện, tư liệu, thời kỳ, nhân vật, địa danh, câu chuyện. */
export async function searchHistory(q: string): Promise<SearchHit[]> {
  const hits: SearchHit[] = [
    ...TIMELINE_EVENTS.map(e => ({title: e.title, category: 'Sự kiện', href: '/timeline?id=' + e.id})),
    ...LIBRARY_ITEMS.map(e => ({title: e.title, category: 'Tư liệu', href: '/library?id=' + e.id})),
    ...ERAS.map(p => ({
      title: p.title,
      category: 'Thời kỳ',
      href: '/timeline?period=' + encodeURIComponent(p.title),
    })),
    ...PEOPLE.map((p, i) => ({title: p[0], category: 'Nhân vật', href: '/library?tab=people&id=p' + i})),
    ...PLACES.map((p, i) => ({title: p[0], category: 'Địa danh', href: '/library?tab=places&id=l' + i})),
    ...STORIES.map((p, i) => ({
      title: p.title,
      category: 'Câu chuyện',
      href: '/library?tab=stories&id=s' + i,
    })),
  ]
  const needle = fold(q.trim())
  return hits.filter(e => fold(e.title).includes(needle)).slice(0, 15)
}
