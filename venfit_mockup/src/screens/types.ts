// 화면 파일마다 meta를 export하면 목록과 주소(#/s/<slug>)가 자동으로 생긴다
export type ScreenGroup = '공통' | '요청자' | '구매 담당자' | '예외·분기' | '협상·법률' | '요청 상태별 조치'

export type ScreenMeta = {
  slug: string // 주소. 소문자·숫자·하이픈
  code: string // 피그마 프레임 번호 (예: '03', '06-A')
  title: string // 피그마 프레임 이름 (번호 뒤)
  group: ScreenGroup
  figma: string // 피그마 node id
  order: number // 목록 정렬
  variants?: { label: string; query: string }[] // 예: 상세 패널 닫힘
  added?: string // 피그마에 없고 명세서 기준으로 추가한 화면이면 근거
}
