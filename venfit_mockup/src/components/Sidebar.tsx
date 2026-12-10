import { useState } from 'react'
import { people, type Persona } from '../data/demo'
import { IconChevron, IconDots, IconErp, IconExternal, IconPlus } from './Icons'
import { SessionMenu } from './Menu'

export type Notice = 'reply' | 'wait' | 'check'
export type Session = {
  id?: string // 실제 앱 세션 id. 제목이 겹쳐도 행이 안 섞이게
  title: string
  href?: string
  notice?: Notice
  noticeText?: string // '회신 2' 처럼 짧은 말. 없으면 기본 문구
  current?: boolean
  prLinked?: boolean // ERP에 등록된 PR이 있어야 메뉴의 ERP 항목이 켜짐
  archived?: boolean
  onArchive?: () => void // 실제 앱: 보관·보관 해제
}

const noticeLabel: Record<Notice, { text: string; sr: string; cls: string }> = {
  reply: { text: '회신', sr: '새 알림: 업체 회신 도착', cls: 'notice-reply' },
  wait: { text: '승인 대기', sr: '새 알림: 승인을 기다리는 중', cls: 'notice-wait' },
  check: { text: '확인 필요', sr: '새 알림: 진행이 멈춰 확인이 필요함', cls: 'notice-check' },
}

function Row({ s }: { s: Session }) {
  const [menu, setMenu] = useState(false)
  const n = s.notice ? noticeLabel[s.notice] : null
  return (
    <div
      className={`side-row${s.current ? ' is-current' : ''}${n ? ' has-notice' : ''}`}
      onContextMenu={(e) => { e.preventDefault(); setMenu(true) }}
    >
      <a href={s.href ?? '#'} aria-current={s.current ? 'page' : undefined}>
        <span className="title">{s.title}</span>
        {n && (
          <span className={`notice ${n.cls}`}>
            <span aria-hidden="true">{s.noticeText ?? n.text}</span>
            <span className="sr-only">{n.sr}</span>
          </span>
        )}
      </a>
      {s.current && (
        <button type="button" className="icon-btn sm" aria-label={`${s.title} 세션 메뉴`} aria-haspopup="menu" aria-expanded={menu} onClick={() => setMenu(true)}>
          <IconDots size={16} />
        </button>
      )}
      {menu && <SessionMenu prLinked={!!s.prLinked} archived={s.archived} onArchive={s.onArchive} onClose={() => setMenu(false)} style={{ top: 'calc(100% + 4px)', right: 0 }} />}
    </div>
  )
}

function Group({ label, sessions, defaultOpen = true }: { label: string; sessions: Session[]; defaultOpen?: boolean }) {
  const [open, setOpen] = useState(defaultOpen)
  if (!sessions.length) return null
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <button type="button" className="side-group-head" aria-expanded={open} onClick={() => setOpen(!open)}>
        {label} <IconChevron />
      </button>
      {open && sessions.map((s) => <Row key={s.id ?? s.title} s={s} />)}
    </div>
  )
}

export type SidebarProps = {
  persona?: Persona
  user?: { name: string; dept: string } // 실제 앱 로그인 사용자. 있으면 persona 대신 씀
  onLogout?: () => void
  logo?: { href: string; label: string }
  today?: Session[]
  past?: Session[]
  archived?: Session[] // 보관함. 접힌 채로 목록 맨 아래
  newChatCurrent?: boolean
  newChatHref?: string
  open?: boolean
}

export function Sidebar({ persona = 'requester', user, onLogout, logo = { href: '#/screens', label: 'Ven:Fit 화면 목록으로' }, today = [], past = [], archived = [], newChatCurrent, newChatHref = '#', open }: SidebarProps) {
  const p = user ?? people[persona]
  return (
    <nav className={`side${open ? ' is-open' : ''}`} aria-label="대화 목록">
      <a href={logo.href} className="side-logo" aria-label={logo.label}>
        <img src="/brand/venfit-web-120x32.svg" width={120} height={32} alt="Ven:Fit" />
      </a>
      <a href={newChatHref} className="side-item" aria-current={newChatCurrent ? 'page' : undefined}>
        <IconPlus /> 새 대화
      </a>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        <Group label="오늘" sessions={today} />
        <Group label="지난 세션" sessions={past} />
        <Group label={`보관함 ${archived.length}`} sessions={archived} defaultOpen={archived.some((s) => s.current)} />
      </div>
      <div className="side-foot">
        <a href="http://localhost:8100" target="_blank" rel="noreferrer" className="side-item">
          <IconErp /> VDF ERP 바로가기
          <span style={{ marginLeft: 'auto', display: 'inline-flex', color: 'var(--color-text-muted)' }}><IconExternal /></span>
          <span className="sr-only">새 창에서 열림</span>
        </a>
        <div className="side-user">
          <div className="t-meta">{p.name}</div>
          <div className="t-caption">{p.dept}</div>
          {onLogout && <button type="button" className="btn btn-text" style={{ padding: 0, minHeight: 32, marginTop: 4 }} onClick={onLogout}>로그아웃</button>}
        </div>
      </div>
    </nav>
  )
}
