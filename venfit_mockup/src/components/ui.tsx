import type { ReactNode } from 'react'
import { IconCheck } from './Icons'

export type MascotState = 'idle' | 'typing' | 'thinking' | 'working' | 'awaiting-approval' | 'completed' | 'needs-review' | 'error'

export function UserMsg({ children }: { children: ReactNode }) {
  return <div className="msg-user"><p>{children}</p></div>
}

// 벤핏 응답: 말풍선 없이 본문 → 카드 → 다음 할 일 → 시각 (FEPART 6.2)
export function BotMsg({ pre, lead, mascot = 'idle', time, children }: { pre?: ReactNode; lead: ReactNode; mascot?: MascotState; time?: string; children?: ReactNode }) {
  return (
    <article className="msg-bot">
      {pre}
      <div className="msg-bot-lead">
        <img src={`/brand/mascot/venfit-mascot-a-${mascot}.svg`} alt="" />
        <p className="t-body">{lead}</p>
      </div>
      {children}
      {time && <span className="t-caption num">{time}</span>}
    </article>
  )
}

export function Card({ title, meta, linked, children, label }: { title: ReactNode; meta?: ReactNode; linked?: boolean; children: ReactNode; label?: string }) {
  return (
    <section className={`card${linked ? ' is-linked' : ''}`} aria-label={label ?? (typeof title === 'string' ? title : undefined)}>
      <div className="card-head">
        <h3>{title}</h3>
        {meta && <span className="t-caption num">{meta}</span>}
      </div>
      {children}
    </section>
  )
}

export function KV({ rows }: { rows: [ReactNode, ReactNode, ReactNode?][] }) {
  return (
    <dl className="kv">
      {rows.map(([k, v, note], i) => (
        <div key={i} style={{ display: 'contents' }}>
          <dt>{k}</dt>
          <dd><span className="num">{v}</span>{note && <span className="t-caption">{note}</span>}</dd>
        </div>
      ))}
    </dl>
  )
}

type BtnKind = 'primary' | 'secondary' | 'choice' | 'text' | 'selected' | 'completed' | 'disabled' | 'destructive'
export function Btn({ kind = 'secondary', href, onClick, children, label, disabled }: { kind?: BtnKind; href?: string; onClick?: () => void; children: ReactNode; label?: string; disabled?: boolean }) {
  const cls = `btn btn-${kind}`
  if (kind === 'completed') return <button type="button" className={cls} aria-disabled="true" aria-label={label}><IconCheck />{children}</button>
  if (kind === 'disabled') return <button type="button" className={cls} disabled aria-label={label}>{children}</button>
  if (href) return <a className={cls} href={href} aria-label={label}>{children}</a>
  return <button type="button" className={cls} onClick={onClick} aria-label={label} disabled={disabled}>{children}</button>
}

// 처리한 카드: 고른 버튼은 completed, 나머지는 disabled, 옆에 처리자·시각
export function DoneActions({ done, rest, by }: { done: string; rest: string[]; by: string }) {
  return (
    <div className="card-actions">
      <Btn kind="completed">{done}</Btn>
      {rest.map((r) => <Btn key={r} kind="disabled">{r}</Btn>)}
      <span className="t-caption num" style={{ marginLeft: 8 }}>{by}</span>
    </div>
  )
}

export type Action = { label: string; href?: string; onClick?: () => void; kind?: BtnKind; disabled?: boolean }
export function NextStep({ question, actions }: { question?: ReactNode; actions: Action[] }) {
  return (
    <div className="next-step">
      {question && <p>{question}</p>}
      <div className="row">
        {actions.map((a, i) => (
          <Btn key={a.label} kind={a.kind ?? (i === 0 ? 'primary' : 'secondary')} href={a.href} onClick={a.onClick} disabled={a.disabled}>{a.label}</Btn>
        ))}
      </div>
    </div>
  )
}

export function Verdict({ v }: { v: 'ok' | 'fail' | 'unknown' }) {
  if (v === 'ok') return <span className="verdict">✓ 충족</span>
  if (v === 'fail') return <span className="verdict verdict-fail">× 불충족</span>
  return <span className="verdict verdict-unknown">? 미확인</span>
}

export function Evidence({ title, verdict, quote, source }: { title: string; verdict?: 'ok' | 'fail' | 'unknown'; quote?: ReactNode; source?: ReactNode }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      <div className="t-body-strong" style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}>
        <span>{title}</span>{verdict && <Verdict v={verdict} />}
      </div>
      {quote && <p className="quote">{quote}</p>}
      {source && <span className="t-caption">{source}</span>}
    </div>
  )
}
