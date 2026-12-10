// FEPART §9 시연 데이터. 화면 사이 값을 맞추려고 한곳에 모음. 모든 값은 가상 데이터.
export const people = {
  requester: { name: '김민준', dept: '설비보전팀 · VDF디스플레이 아산 제1공장' },
  buyer: { name: '박민수', dept: '아산 구매팀 · VDF디스플레이 아산 제1공장' },
} as const

export type Persona = keyof typeof people

export const pr = {
  id: 'PR-1043',
  line: '품목행 10',
  matCode: 'MAT-100110',
  item: '글라스 리프트 핀',
  model: 'LP-A6120',
  spec: '알루미나 세라믹, Ø6×120mm, CVD 서셉터용',
  qty: '20 EA',
  due: '2026년 12월 24일 (목)',
  dueShort: '12월 24일',
  use: 'TFE 증착기 A 정기 교체',
}

export const rfq = { id: 'RFQ-20261207-001', deadline: '12월 11일 (금) 18:00' }

export const quotes = {
  uni: { name: '유니진공', code: 'V14', unit: '98,000원', goods: '1,960,000원', total: '2,156,000원', lead: '12월 18일', leadNote: '확정', email: 'quote@unijin.example', pay: '월말 마감 익월 30일 현금', moq: '10 EA' },
  grip: { name: '진공그립텍', code: 'V16', unit: '101,000원', goods: '2,020,000원', total: '2,222,000원', lead: '12월 20일', leadNote: '추정', email: 'sales@vgrip.example', pay: '납품 후 60일 현금', moq: '30 EA' },
}

export const erpReceipt = 'Q-20261209-0457'

export const to = (slug: string, query = '') => `#/s/${slug}${query ? `?${query}` : ''}`

// 구매 담당자 대화 목록의 지난 세션 (알림 포함)
export const buyerPast = [
  { title: 'RFQ-20261204-002 견적요청', notice: 'reply' as const, noticeText: '회신 2' },
  { title: 'PR-1038 견적 비교', notice: 'wait' as const },
]
