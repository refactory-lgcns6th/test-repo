import { useState, type ReactNode } from 'react'
import { Composer } from './Composer'
import { IconClose, IconPanel } from './Icons'
import { Sidebar, type SidebarProps } from './Sidebar'

export type PanelSpec = { title: string; body: ReactNode }

type Props = {
  sidebar: SidebarProps
  header: ReactNode // 머리줄 왼쪽(제목·PR 번호·날짜)
  headerActions?: ReactNode
  banner?: ReactNode
  detailsOpen?: boolean
  stages?: ReactNode // 머리줄 오른쪽 구매 진행 단계
  children: ReactNode // 대화 열
  home?: boolean // 첫 화면 여백
  chips?: string[]
  predictions?: string[]
  ghostWhenEmpty?: boolean
  placeholder?: string
  working?: boolean
  composerDisabled?: boolean
  readOnly?: boolean
  onSend: (text: string) => void
  onStop?: () => void // 일하는 중 멈추기
  above?: ReactNode // 칩 위 한 줄 안내(연결 오류 등)
  note?: string // 입력창 아래 안내
  panel?: PanelSpec | null
  onClosePanel?: () => void
  onTogglePanel?: () => void // 패널을 열 수 있는 대상이 있을 때만
}

// 뼈대: 사이드바 | 본문(머리줄 · 대화 · 입력창) | 상세 패널
export function ChatScreen(p: Props) {
  const [fill, setFill] = useState<{ text: string; n: number }>()
  return (
    <div className={`app${p.panel ? '' : ' no-panel'}`}>
      <Sidebar {...p.sidebar} />
      <main className="main">
        <header className="top">
          <div className="top-title">{p.header}</div>
          {p.headerActions}
          {p.onTogglePanel && (
            <div className="top-actions" style={p.stages ? { marginLeft: 0 } : undefined}>
              <button type="button" className="btn btn-ghost btn-ico" aria-label="상세 패널" aria-pressed={!!p.detailsOpen} onClick={p.onTogglePanel}><IconPanel /></button>
            </div>
          )}
        </header>
        {p.stages}
        {p.banner}
        <div className="thread">
          <div className={`col${p.home ? ' home' : ''}`}>{p.children}</div>
        </div>
        {!p.readOnly && <div className="dock"><div className="dock-in">
          {p.above}
          {!!p.chips?.length && (
            <div className="chips" aria-label="추천 문장">
              {p.chips.slice(0, 3).map((c) => <button key={c} type="button" className="chip" onClick={() => setFill({ text: c, n: (fill?.n ?? 0) + 1 })}>{c}</button>)}
            </div>
          )}
          <Composer
            predictions={p.predictions ?? p.chips ?? []}
            ghostWhenEmpty={p.ghostWhenEmpty}
            placeholder={p.placeholder}
            working={p.working}
            disabled={p.composerDisabled}
            fill={fill}
            onSend={p.onSend}
            onStop={p.onStop}
          />
          {p.note && <p className="dock-note">{p.note}</p>}
        </div></div>}
      </main>
      {p.panel && (
        <aside className="panel" aria-label={p.panel.title}>
          <div className="panel-head">
            <h2>{p.panel.title}</h2>
            <button type="button" className="btn btn-ghost btn-ico" aria-label="패널 닫기" onClick={p.onClosePanel}><IconClose /></button>
          </div>
          <div className="panel-body">{p.panel.body}</div>
        </aside>
      )}
    </div>
  )
}
