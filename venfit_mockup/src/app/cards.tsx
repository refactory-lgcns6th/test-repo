import { useState, type CSSProperties, type ReactNode } from 'react'
import type { Card as CardData, CardAction } from '../../shared/contract'
import { IconChevronRight, IconExternal } from '../components/Icons'
import { Btn, Card, DoneActions, Evidence, KV, Verdict } from '../components/ui'
import { stamp } from './api'
import { QuoteBars, SuccessMark } from './Work'

// 상세 패널에 띄울 대상. 내용은 늘 최신 카드에서 다시 그림(카드가 갱신돼도 패널이 따라감)
export type PanelRef = { cardId: string; key: string }

type Props = {
  card: CardData
  busy: boolean
  panel: PanelRef | null
  onAct: (cardId: string, action: string, payload?: unknown) => void
  onSend: (text: string) => void
  onPanel: (p: PanelRef) => void
}

type Done = { action: string; label: string; by: string; at: string }

function Actions({ actions, done, busy, onPress }: { actions: CardAction[]; done?: Done; busy: boolean; onPress: (a: CardAction) => void }) {
  if (done) return <DoneActions done={done.label} rest={actions.filter((a) => a.id !== done.action).map((a) => a.label)} by={`${done.by} · ${stamp(done.at)}`} />
  if (!actions.length) return null
  const marked = actions.some((a) => a.kind)
  return (
    <div className="card-actions">
      {actions.map((a, i) => (
        <Btn key={a.id} kind={a.kind ?? (!marked && i === 0 ? 'primary' : 'secondary')} disabled={busy} onClick={() => onPress(a)}>{a.label}</Btn>
      ))}
    </div>
  )
}

const statusText = (s: string) => (s === 'ok' || s === '확인' ? '✓ 확인' : s === 'unknown' || s === '미확인' ? '? 미확인' : s)

// 05 브리핑·00-B 최근 요청 목록 모양. 첫 화면과 briefing 카드가 같이 씀
export function BriefList({ items, numbered, busy, onSend }: { items: { title: string; sub: string; action: string; send: string }[]; numbered: boolean; busy: boolean; onSend: (text: string) => void }) {
  const List = numbered ? 'ol' : 'ul'
  return (
    <List style={{ listStyle: 'none', margin: 0, padding: 0 }}>
      {items.map((t, i) => (
        <li key={`${t.title}-${i}`} style={{ display: 'flex', alignItems: 'center', gap: 16, padding: '16px 0', borderBottom: '1px solid var(--color-border)' }}>
          {numbered && <span className="t-caption num" style={{ width: 24, flex: 'none' }}>{i + 1}</span>}
          <div style={{ flex: '1 1 auto', minWidth: 0, display: 'flex', flexDirection: 'column' }}>
            <span className="t-body-strong num">{t.title}</span>
            <span className="t-meta c-secondary num">{t.sub}</span>
          </div>
          {t.action && (
            <button type="button" className="btn btn-text" style={{ color: 'var(--color-text)' }} disabled={busy} onClick={() => onSend(t.send)}>
              {t.action} <IconChevronRight />
            </button>
          )}
        </li>
      ))}
    </List>
  )
}

const linkBtn: CSSProperties = { display: 'inline-flex', alignItems: 'center', gap: 4, border: 0, background: 'none', padding: 0, cursor: 'pointer', textDecoration: 'underline', whiteSpace: 'nowrap' }
const field: CSSProperties = { width: '100%', minHeight: 44, padding: '10px 12px', border: '1px solid var(--color-border-strong)', borderRadius: 'var(--radius-control)', background: 'var(--color-surface-raised)', fontSize: 15, lineHeight: 1.6 }

function Vendors({ card: c, busy, panel, onAct, onPanel }: Props & { card: Extract<CardData, { type: 'vendors' }> }) {
  const [picked, setPicked] = useState(() => new Set(c.rows.filter((r) => r.selected).map((r) => r.code)))
  const hasCheck = c.rows.some((r) => r.selectable)
  // columns가 업체·판정까지 담아 오면 그대로, cells 머리글만 오면 앞 두 열을 붙임
  const head = c.columns.length === (c.rows[0]?.cells.length ?? 0) + 2 ? c.columns : ['업체', '판정', ...c.columns]
  const open = (code: string) => onPanel({ cardId: c.id, key: code })
  const toggle = (code: string) => { const n = new Set(picked); if (n.has(code)) n.delete(code); else n.add(code); setPicked(n) }
  return (
    <Card title={c.title} meta={c.meta} linked={panel?.cardId === c.id}>
      <div className="tbl-wrap">
        <table className="tbl">
          <thead>
            <tr>
              {hasCheck && <th style={{ width: 36 }}><span className="sr-only">견적 요청 선택</span></th>}
              {head.map((h) => <th key={h}>{h}</th>)}
              <th><span className="sr-only">평가 근거</span></th>
            </tr>
          </thead>
          <tbody>
            {c.rows.map((r) => {
              const shown = panel?.cardId === c.id && panel.key === r.code
              return (
                <tr key={r.code} className={shown ? 'is-focus' : undefined} onClick={() => open(r.code)} style={{ cursor: 'pointer' }}>
                  {hasCheck && (
                    <td onClick={(e) => e.stopPropagation()}>
                      {r.selectable && <input type="checkbox" aria-label={`${r.name} 선택`} checked={picked.has(r.code)} disabled={busy || !!c.done} onChange={() => toggle(r.code)} />}
                    </td>
                  )}
                  <td><span className="t-body-strong" style={{ fontSize: 13 }}>{r.name}</span>{r.sub && <> <span className="t-caption">{r.sub}</span></>}</td>
                  <td><Verdict v={r.verdict} /></td>
                  {r.cells.map((v, i) => <td key={i} className={r.verdict === 'fail' ? 'c-secondary' : undefined}>{v}</td>)}
                  <td>
                    <button type="button" className="btn-text" style={linkBtn} aria-pressed={shown} aria-label={`${r.name} 평가 근거 보기`} onClick={(e) => { e.stopPropagation(); open(r.code) }}>근거</button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <Actions actions={c.actions} done={c.done} busy={busy} onPress={(a) => onAct(c.id, a.id, { selected: [...picked] })} />
    </Card>
  )
}

function Mail({ card: c, busy, panel, onAct, onPanel }: Props & { card: Extract<CardData, { type: 'mail' }> }) {
  const [draft, setDraft] = useState<{ to: string; subject: string; body: string } | null>(null)
  const shown = panel?.cardId === c.id
  const summary = c.body.split('\n').find((l) => l.trim()) ?? ''
  const state = { approved: '승인함', sent: '보냄', rejected: '거절함', draft: '' }[c.status]
  if (draft) {
    const set = (k: keyof typeof draft) => (e: { target: { value: string } }) => setDraft({ ...draft, [k]: e.target.value })
    const id = `mail-${c.id}`
    return (
      <Card title={`${c.title} 수정`} meta="저장 전">
        <form style={{ display: 'flex', flexDirection: 'column', gap: 16 }} onSubmit={(e) => { e.preventDefault(); onAct(c.id, 'edit', draft); setDraft(null) }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <label htmlFor={`${id}-to`} className="t-meta c-secondary">받는 사람</label>
            <input id={`${id}-to`} type="email" required style={field} value={draft.to} onChange={set('to')} />
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <label htmlFor={`${id}-subject`} className="t-meta c-secondary">제목</label>
            <input id={`${id}-subject`} type="text" required style={field} value={draft.subject} onChange={set('subject')} />
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <label htmlFor={`${id}-body`} className="t-meta c-secondary">본문</label>
            <textarea id={`${id}-body`} rows={12} required style={{ ...field, resize: 'vertical' }} value={draft.body} onChange={set('body')} />
          </div>
          <div className="card-actions">
            <button type="submit" className="btn btn-primary" disabled={busy}>저장</button>
            <Btn onClick={() => setDraft(null)}>취소</Btn>
            <span className="t-caption" style={{ marginLeft: 8 }}>저장하면 v{c.version + 1}이 되고, 다시 승인해야 보내져요.</span>
          </div>
        </form>
      </Card>
    )
  }
  return (
    <Card
      title={c.title}
      linked={shown}
      meta={shown ? '오른쪽에 전문' : <button type="button" className="btn btn-text" style={{ color: 'var(--color-text)' }} onClick={() => onPanel({ cardId: c.id, key: 'mail' })}>전문 보기</button>}
    >
      <KV rows={[
        ['받는 사람', c.to],
        ['제목', c.subject],
        ['본문', summary],
        ...(state && !c.done ? [['상태', state] as [string, string]] : []),
      ]} />
      <Actions
        actions={c.actions}
        done={c.done}
        busy={busy}
        onPress={(a) => (a.id === 'edit' ? setDraft({ to: c.to, subject: c.subject, body: c.body }) : onAct(c.id, a.id))}
      />
    </Card>
  )
}

export function CardView(p: Props) {
  const { card: c, busy, panel, onAct, onSend, onPanel } = p
  switch (c.type) {
    case 'kv': {
      if (!c.rows.some((r) => r.status)) return <Card title={c.title} meta={c.meta}><KV rows={c.rows.map((r) => [r.label, r.value, r.note])} /></Card>
      return (
        <Card title={c.title} meta={c.meta}>
          <dl className="kv" style={{ gridTemplateColumns: '112px 1fr auto' }}>
            {c.rows.map((r, i) => (
              <div key={i} style={{ display: 'contents' }}>
                <dt>{r.label}</dt>
                <dd>{r.value}{r.note && <span className="t-caption">{r.note}</span>}</dd>
                <dd className="t-meta" style={{ fontWeight: statusText(r.status ?? '') === '? 미확인' ? 600 : 500 }}>{r.status ? statusText(r.status) : ''}</dd>
              </div>
            ))}
          </dl>
        </Card>
      )
    }
    case 'erp_item':
    case 'bundle':
      return (
        <Card title={c.title} meta={c.meta}>
          <KV rows={c.rows.map((r) => [r.label, r.value, r.note])} />
          <Actions actions={c.actions} done={c.done} busy={busy} onPress={(a) => onAct(c.id, a.id)} />
        </Card>
      )
    case 'vendors':
      return <Vendors {...p} card={c} />
    case 'mail':
      return <Mail {...p} card={c} />
    case 'table': {
      const hasSrc = c.rows.some((r) => r.source)
      return (
        <Card title={c.title} meta={c.meta} linked={panel?.cardId === c.id}>
          {c.title.startsWith('견적 비교') && <QuoteBars rows={c.rows} />}
          <div className="tbl-wrap">
            <table className="tbl num">
              <thead><tr>{c.columns.map((h) => <th key={h}>{h}</th>)}{hasSrc && <th>원본</th>}</tr></thead>
              <tbody>
                {c.rows.map((r, i) => (
                  <tr key={i} className={i === 0 && c.title.startsWith('견적 비교') ? 'is-best' : undefined}>
                    {r.cells.map((v, j) => <td key={j}>{v}</td>)}
                    {hasSrc && (
                      <td>
                        {r.source && (
                          <button type="button" className="btn-text" style={linkBtn} aria-pressed={panel?.cardId === c.id && panel.key === String(i)} aria-label={`${r.cells[0] ?? ''} 원본 보기`} onClick={() => onPanel({ cardId: c.id, key: String(i) })}>
                            원본 <IconExternal size={12} />
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!!c.notes?.length && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              {c.notes.map((n, i) => <span key={i} className="t-caption num">{n}</span>)}
            </div>
          )}
        </Card>
      )
    }
    case 'result':
      return (
        <Card title={c.title}>
          {c.tone === 'ok' && <SuccessMark />}
          {c.tone === 'fail' && <p className="t-meta c-danger" style={{ margin: 0, fontWeight: 600 }}>× 실패</p>}
          <KV rows={c.rows.map((r) => [r.label, r.value])} />
          {c.note && <span className="t-caption">{c.note}</span>}
          {c.link && (
            <a className="btn btn-text" href={c.link.href} target="_blank" rel="noreferrer" style={{ alignSelf: 'flex-start', padding: 0, color: 'var(--color-text)' }}>
              {c.link.label} <IconExternal /><span className="sr-only">새 창에서 열림</span>
            </a>
          )}
        </Card>
      )
    case 'human_check':
      return (
        <Card title={c.title}>
          <KV rows={c.rows.map((r) => [r.label, r.danger ? <span className="c-danger">{r.value}</span> : r.value])} />
          {!!c.options.length && (
            <dl className="kv" style={{ paddingTop: 16, borderTop: '1px solid var(--color-border)', rowGap: 8 }}>
              {c.options.map((o) => (
                <div key={o.label} style={{ display: 'contents' }}>
                  <dt style={{ color: 'var(--color-text)', fontWeight: 600 }}>{o.label}</dt>
                  <dd className="t-meta c-secondary">{o.desc}</dd>
                </div>
              ))}
            </dl>
          )}
          <Actions actions={c.actions} done={c.done} busy={busy} onPress={(a) => onAct(c.id, a.id)} />
        </Card>
      )
    case 'legal': {
      const count = (['위험', '주의', '판단 불가', '해당 없음'] as const).map((l) => [l, c.items.filter((x) => x.level === l).length] as const).filter(([, n]) => n)
      return (
        <Card title={c.title}>
          {!!count.length && <p className="t-meta" style={{ margin: 0 }}>판정 · {count.map(([l, n]) => `${l} ${n}건`).join(' · ')}</p>}
          <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 16 }}>
            {c.items.map((r, i) => (
              <li key={i} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                <span className="t-body-strong" style={{ display: 'flex', gap: 12 }}>
                  <span className={r.level === '위험' ? 'c-danger' : undefined} style={{ flex: 'none', minWidth: 64 }}>{r.level}</span>
                  <span>{r.article}</span>
                </span>
                <span className="t-body" style={{ paddingLeft: 76 }}>{r.why}</span>
                {r.quote && <p className="quote" style={{ paddingLeft: 76 }}>“{r.quote}”</p>}
                <span className="t-caption" style={{ paddingLeft: 76 }}>{r.source}</span>
              </li>
            ))}
          </ul>
          {c.note && <span className="t-caption">{c.note}</span>}
        </Card>
      )
    }
    case 'briefing':
      return (
        <Card title={c.title}>
          <BriefList items={c.items} numbered busy={busy} onSend={onSend} />
          {c.meta && <span className="t-caption num">{c.meta}</span>}
        </Card>
      )
  }
}

// 상세 패널 제목·본문. 카드나 대상이 사라졌으면 null
export function panelFor(card: CardData | undefined, key: string): { title: string; body: ReactNode } | null {
  if (card?.type === 'vendors') {
    const r = card.rows.find((x) => x.code === key)
    if (!r) return null
    return {
      title: `${r.name} 평가 근거`,
      body: (
        <>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <span className="t-title">{r.sub ? `${r.name} · ${r.sub}` : r.name} · <Verdict v={r.verdict} /></span>
            {r.summary && <span className="t-meta c-secondary">{r.summary}</span>}
          </div>
          {r.evidence?.length
            ? r.evidence.map((e, i) => <Evidence key={i} title={e.title} verdict={e.verdict} quote={e.quote && `“${e.quote}”`} source={e.source} />)
            : <p className="t-caption" style={{ margin: 0 }}>모은 근거가 아직 없어요.</p>}
        </>
      ),
    }
  }
  if (card?.type === 'mail') {
    return {
      title: `${card.vendor} 메일 초안 v${card.version}`,
      body: (
        <>
          <div style={{ paddingBottom: 24, borderBottom: '1px solid var(--color-border)' }}>
            <KV rows={[['받는 사람', card.to], ['제목', card.subject]]} />
          </div>
          <p className="t-body num" style={{ margin: 0, whiteSpace: 'pre-line' }}>{card.body}</p>
        </>
      ),
    }
  }
  if (card?.type === 'table') {
    const src = card.rows[Number(key)]?.source
    if (!src) return null
    return {
      title: src.title,
      body: (
        <ol className="panel-card" style={{ margin: 0, listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 8 }} aria-label="원문">
          {src.lines.map((line, i) => (
            <li key={i} className="t-meta num" style={{ display: 'flex', gap: 12, fontWeight: 400 }}><span className="c-muted" style={{ flex: 'none', width: 16 }}>{i + 1}</span><span>{line}</span></li>
          ))}
        </ol>
      ),
    }
  }
  return null
}
