import { useEffect, useRef, type ReactNode } from 'react'
import { to } from '../data/demo'

type Props = {
  label: string
  onClose: () => void
  style?: React.CSSProperties
  children: ReactNode
}

// 바깥 클릭·Esc로 닫고, 닫으면 연 버튼으로 포커스를 돌려준다 (FEPART 6.9)
export function Menu({ label, onClose, style, children }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    ref.current?.querySelector('button')?.focus()
    const onDown = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) onClose() }
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
      opener?.focus()
    }
  }, [onClose])
  return (
    <div ref={ref} className="menu" role="menu" aria-label={label} style={style}>
      {children}
    </div>
  )
}

export function SessionMenu({ onClose, prLinked, style, archived, onArchive }: { onClose: () => void; prLinked: boolean; style?: React.CSSProperties; archived?: boolean; onArchive?: () => void }) {
  return (
    <Menu label="세션 메뉴" onClose={onClose} style={style}>
      <button role="menuitem" disabled={!prLinked} onClick={onClose}>ERP에서 PR 열기</button>
      <button role="menuitem" disabled={!prLinked} onClick={onClose}>구매요청 번호 복사</button>
      <button role="menuitem" onClick={onClose}>세션 이름 변경</button>
      <button role="menuitem" onClick={onClose}>세션 고정</button>
      <button role="menuitem" onClick={() => { onClose(); onArchive?.() }}>{archived ? '보관 해제' : '세션 보관'}</button>
      <button role="menuitem" className="danger" onClick={onClose}>세션 삭제</button>
      <p className="menu-note t-caption" style={{ margin: 0 }}>{onArchive ? '보관한 세션은 목록 아래 보관함에 있어요.' : '세션 변경 기능은 FE 연결이 필요해요.'}</p>
    </Menu>
  )
}

export function WorkMenu({ onClose, style }: { onClose: () => void; style?: React.CSSProperties }) {
  return (
    <Menu label="구매 업무 메뉴" onClose={onClose} style={style}>
      <button role="menuitem" onClick={() => { onClose(); location.hash = to('pr-detail') }}>구매요청 상세</button>
      <button role="menuitem" onClick={() => { onClose(); location.hash = to('work-history', 'tab=history') }}>구매 업무 진행 이력</button>
      <button role="menuitem" onClick={() => { onClose(); location.hash = to('work-history', 'tab=docs') }}>관련 문서 및 첨부파일</button>
    </Menu>
  )
}
