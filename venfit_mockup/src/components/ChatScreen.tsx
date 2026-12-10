import { useState, type ReactNode } from 'react'
import { Composer } from './Composer'
import { IconClose, IconDots, IconMenu } from './Icons'
import { WorkMenu } from './Menu'
import { Sidebar, type SidebarProps } from './Sidebar'
import { UserMsg } from './ui'

export type Chip = string | { label: string; href: string }

export type PanelSpec = {
  title: string
  body: ReactNode
  foot?: ReactNode
}

type Props = {
  sidebar: SidebarProps
  title: string
  workMenu?: boolean // 제목 옆 ··· 구매 업무 메뉴
  headerRight?: ReactNode
  children: ReactNode // 대화 메시지들
  chips?: Chip[]
  predictions?: string[]
  initialTyped?: string
  note?: string // 입력창 아래 caption
  attach?: boolean
  panel?: PanelSpec
  panelOpen?: boolean
  composerDisabled?: boolean
  center?: boolean // 첫 화면 브리핑처럼 대화 열을 세로 가운데에 둠
  placeholder?: string
  panelOpenLabel?: string // 패널이 닫혔을 때 헤더의 다시 열기 버튼 문구
  panelShown?: boolean // 화면 파일이 패널 열림을 직접 다룰 때
  onPanelShownChange?: (open: boolean) => void
  onSend?: (text: string) => void // 실제 앱: 칩·입력창 문장을 화면이 받아 보냄
  above?: ReactNode // 실제 앱: 입력창 위 한 줄 안내
  top?: ReactNode // 실제 앱: 헤더 아래 구매 진행 단계
}

const panelQueryClosed = () => new URLSearchParams(location.hash.split('?')[1] ?? '').get('panel') === '0'

export function ChatScreen({ sidebar, title, workMenu = true, headerRight, children, chips = [], predictions = [], initialTyped, note = '메일 발송과 ERP 전송은 승인한 뒤에만 실행돼요.', attach = true, panel, panelOpen = true, composerDisabled, center, placeholder, panelOpenLabel, panelShown, onPanelShownChange, onSend, above, top }: Props) {
  const [sent, setSent] = useState<string[]>([])
  const [menu, setMenu] = useState(false)
  const [side, setSide] = useState(false)
  const [ownPanel, setOwnPanel] = useState(panelOpen && !panelQueryClosed())
  const showPanel = panelShown ?? ownPanel
  const setShowPanel = (v: boolean) => { setOwnPanel(v); onPanelShownChange?.(v) }
  // 칩 문장은 입력 중 자동완성 후보로만 쓰고, 빈 입력창 고스트는 화면이 predictions를 줄 때만 보임
  const send = onSend ?? ((t: string) => setSent([...sent, t]))
  const preds = predictions.length ? predictions : chips.map((c) => (typeof c === 'string' ? c : c.label))

  return (
    <div className="shell">
      <Sidebar {...sidebar} open={side} />
      <main className="shell-main">
        <header className="shell-header">
          <h1 style={{ position: 'relative' }}>
            <button type="button" className="icon-btn menu-toggle" aria-label="대화 목록 열기" aria-expanded={side} onClick={() => setSide(!side)}><IconMenu /></button>
            <span className="shell-title">{title}</span>
            {title && workMenu && (
              <>
                <button type="button" className="icon-btn sm" aria-label="구매 업무 메뉴 열기" aria-haspopup="menu" aria-expanded={menu} onClick={() => setMenu(true)}><IconDots size={16} /></button>
                {menu && <WorkMenu onClose={() => setMenu(false)} style={{ top: 'calc(100% + 8px)', left: 0 }} />}
              </>
            )}
          </h1>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {headerRight && <span className="t-caption num">{headerRight}</span>}
            {panel && !showPanel && <button type="button" className="btn btn-text" onClick={() => setShowPanel(true)}>{panelOpenLabel ?? `${panel.title} 열기`}</button>}
          </div>
        </header>
        {top && <div className="shell-top">{top}</div>}
        <div className="shell-scroll" style={center ? { display: 'flex', flexDirection: 'column', justifyContent: 'center' } : undefined}>
          <div className="shell-column" style={center ? { width: '100%' } : undefined}>
            {children}
            {sent.map((t, i) => <UserMsg key={i}>{t}</UserMsg>)}
          </div>
        </div>
        <div className="shell-bottom">
          <div className="shell-bottom-inner">
            {above}
            {chips.length > 0 && (
              <div className="chips" aria-label="추천 대화">
                {chips.slice(0, 3).map((c) => typeof c === 'string'
                  ? <button key={c} type="button" className="chip" disabled={onSend && composerDisabled} onClick={() => send(c)}><span className="chip-lens" aria-hidden="true" />{c}</button>
                  : <a key={c.label} className="chip" href={c.href}><span className="chip-lens" aria-hidden="true" />{c.label}</a>)}
              </div>
            )}
            <Composer predictions={preds} ghostWhenEmpty={predictions.length > 0} placeholder={placeholder} initialTyped={initialTyped} attach={attach} disabled={composerDisabled} onSend={send} />
            {note && <p className="composer-note t-caption">{note}</p>}
          </div>
        </div>
      </main>
      {panel && showPanel && (
        <aside className="panel" aria-label={panel.title}>
          <div className="panel-head">
            <h2>{panel.title}</h2>
            <button type="button" className="icon-btn" aria-label="패널 닫기" onClick={() => setShowPanel(false)}><IconClose /></button>
          </div>
          <div className="panel-body">{panel.body}</div>
          {panel.foot && <div className="panel-foot">{panel.foot}</div>}
        </aside>
      )}
    </div>
  )
}
