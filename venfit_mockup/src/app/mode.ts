// 화면 모드: html[data-theme]로 색을 바꿈. ''는 기본, 'team light'는 라이트, 'team dark'는 다크
export type Mode = '' | 'team light' | 'team dark'

export const MODES: { value: Mode; label: string }[] = [
  { value: '', label: '기본 모드' },
  { value: 'team light', label: '라이트 모드' },
  { value: 'team dark', label: '다크 모드' },
]

const KEY = 'venfit.mode'

export const savedMode = (): Mode => {
  const v = localStorage.getItem(KEY)
  return MODES.some((m) => m.value === v) ? (v as Mode) : ''
}

export const applyMode = (m: Mode) => {
  document.documentElement.dataset.theme = m
  localStorage.setItem(KEY, m)
}
