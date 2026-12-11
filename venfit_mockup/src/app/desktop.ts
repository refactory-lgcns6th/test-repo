import type { Notice } from '../../shared/contract'

export type DesktopNotice = { id: string; kind: Notice; title: string; text: string; href: string }

// desktop/preload.cjs가 넣어 주는 통로. 브라우저에서 열면 undefined
export const desktop = (window as unknown as {
  venfit?: {
    notify: (n: DesktopNotice) => void
    open: (href?: string) => void
    hover: (on: boolean) => void
    drag: (phase: 'start' | 'move' | 'end') => void
    onNotice: (fn: (n: DesktopNotice) => void) => void
  }
}).venfit

export const noticeTitle: Record<Notice, string> = {
  reply: '업체 회신이 도착했어요',
  wait: '승인을 기다리고 있어요',
  check: '확인이 필요해요',
}
