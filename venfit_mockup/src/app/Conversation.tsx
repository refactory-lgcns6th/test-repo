import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { ChatMessage, Role, Session, SessionSummary, StreamEvent } from '../../shared/contract'
import { ChatScreen } from '../components/ChatScreen'
import type { SidebarProps } from '../components/Sidebar'
import { NextStep } from '../components/ui'
import { api } from './api'
import { CardView, panelFor, type PanelRef } from './cards'
import { FlowText } from './FlowText'
import { StageBar, TraceSummary, WorkLive, type LiveStep } from './Work'

type Props = {
  id: string
  role?: Role
  sidebar: SidebarProps
  stampFromList?: string // 사이드바 목록의 updatedAt. 바뀌면 다른 계정·업체 회신 변화로 보고 다시 불러옴
  takePending: (id: string) => string | undefined // 첫 화면에서 넘어온 첫 문장
  onSummary: (s: SessionSummary) => void
  onBusy: (busy: boolean) => void // 사이드바에 '일하는 중' 표시
  refresh: () => void // 사이드바 세션 목록 다시 불러오기
}

let seq = 0
const local = (role: ChatMessage['role'], text: string, mascot?: ChatMessage['mascot']): ChatMessage =>
  ({ id: `local-${role}-${++seq}`, role, text, cards: [], mascot, at: new Date().toISOString() })

// 첫 번째로 열 수 있는 상세(업체 근거·메일 전문·견적 원본). 머리줄 패널 버튼이 이걸 엶
const firstPanel = (msgs: ChatMessage[]): PanelRef | null => {
  for (const m of [...msgs].reverse()) {
    for (const c of m.cards) {
      if (c.type === 'vendors' && c.rows[0]) return { cardId: c.id, key: c.rows[0].code }
      if (c.type === 'mail') return { cardId: c.id, key: 'mail' }
      if (c.type === 'table') { const i = c.rows.findIndex((r) => r.source); if (i >= 0) return { cardId: c.id, key: String(i) } }
    }
  }
  return null
}

export function Conversation({ id, role, sidebar, stampFromList, takePending, onSummary, onBusy, refresh }: Props) {
  const [session, setSession] = useState<Session | null>(null)
  const [busy, setBusy] = useState(false)
  const [steps, setSteps] = useState<LiveStep[]>([]) // 이번 답을 만드는 동안 받은 진행 문구와 받은 시각
  const [panel, setPanel] = useState<PanelRef | null>(null)
  const end = useRef<HTMLDivElement>(null)
  const busyRef = useRef(false)
  const abort = useRef<AbortController | null>(null)
  const fresh = useRef(new Set<string>()) // 이 화면에서 방금 도착한 답: 글자를 흘려 보여 줌
  const [flowed, setFlowed] = useState<Set<string>>(new Set())

  // 대화 칸만 스크롤함(scrollIntoView는 창 전체까지 끌어내려서 쓰지 않음)
  const scroller = () => end.current?.closest('.thread') as HTMLElement | null
  const toBottom = (behavior: ScrollBehavior = 'smooth') => { const el = scroller(); el?.scrollTo({ top: el.scrollHeight, behavior }) }
  // 글자가 흐르는 동안 아래를 보고 있던 사람만 따라 내려 줌
  const follow = () => {
    const el = scroller()
    if (el && el.scrollHeight - el.scrollTop - el.clientHeight < 200) toBottom('auto')
  }
  const append = (m: ChatMessage) => setSession((s) => s && { ...s, messages: [...s.messages, m] })
  const fail = (text: string) => append(local('assistant', text, 'error'))

  const onEvent = (e: StreamEvent) => {
    if (e.type === 'status') setSteps((s) => (s[s.length - 1]?.text === e.text ? s : [...s, { text: e.text, at: Date.now() }]))
    else if (e.type === 'error') fail(e.text)
    else if (e.type === 'message') {
      if (e.message.role === 'assistant') fresh.current.add(e.message.id)
      setSession((s) => {
        if (!s) return s
        // 서버가 사용자 말을 되돌려 주면 먼저 붙여 둔 말풍선과 바꿈
        const i = e.message.role === 'user' ? s.messages.findIndex((m) => m.id.startsWith('local-user') && m.text === e.message.text) : -1
        const messages = i < 0 ? [...s.messages, e.message] : s.messages.map((m, j) => (j === i ? e.message : m))
        return { ...s, messages }
      })
    } else if (e.type === 'card') {
      setSession((s) => s && {
        ...s,
        messages: s.messages.map((m) => (m.id !== e.messageId ? m : { ...m, cards: m.cards.map((c) => (c.id === e.card.id ? e.card : c)) })),
      })
    } else if (e.type === 'session') {
      setSession((s) => s && { ...s, ...e.session })
      onSummary(e.session)
    }
  }

  const run = async (go: (signal: AbortSignal) => Promise<void>) => {
    busyRef.current = true
    setBusy(true)
    onBusy(true)
    setSteps([{ text: '요청을 읽는 중', at: Date.now() }])
    const ctl = new AbortController()
    abort.current = ctl
    try { await go(ctl.signal) } catch (err) {
      if (ctl.signal.aborted) append(local('event', '기다리기를 멈췄어요 · 이미 시작한 일은 끝나면 여기에 나타나요'))
      else fail((err as Error).message)
    }
    abort.current = null
    busyRef.current = false
    setBusy(false)
    onBusy(false)
  }
  // 멈추기: 이 화면이 답을 기다리는 것만 그만둠(서버가 하던 일은 끝까지 가고, 목록 폴링으로 다시 불러옴)
  const stop = () => abort.current?.abort()

  const send = (text: string) => {
    if (busyRef.current || !text.trim()) return
    append(local('user', text))
    run((signal) => api.send(id, text, onEvent, signal))
  }
  const act = (cardId: string, action: string, payload?: unknown) => {
    if (busyRef.current) return
    run((signal) => api.act(id, { cardId, action, payload }, onEvent, signal))
  }

  // 열어 본 세션은 알림을 지우고 사이드바에도 바로 반영
  const markRead = (s: Session, always = false) => {
    if (always || s.notice) api.read(id).then(refresh).catch(() => {})
  }

  // 처음 열 때: 불러오고, 알림 지우고, 첫 화면에서 넘어온 문장이 있으면 보냄
  useEffect(() => {
    let live = true
    api.session(id).then((s) => {
      if (!live) return
      setSession(s)
      markRead(s, true)
      const first = takePending(id)
      if (first) send(first)
    }).catch((e: Error) => live && setSession({ id, title: '', updatedAt: '', messages: [local('assistant', e.message, 'error')] }))
    return () => { live = false; abort.current?.abort(); onBusy(false) }
  }, [id])

  // 폴링으로 목록의 updatedAt이 바뀌었는데 지금 보내는 중이 아니면 다시 불러옴
  useEffect(() => {
    if (!session || !stampFromList || busyRef.current || stampFromList === session.updatedAt) return
    let live = true
    api.session(id).then((s) => { if (live && !busyRef.current) { setSession(s); markRead(s) } }).catch(() => {})
    return () => { live = false }
  }, [stampFromList])

  const count = session?.messages.length ?? 0
  // 세션을 열면 스크롤 없이 바로 마지막 대화에서 시작하고, 그 뒤 새로 붙는 말만 부드럽게 따라 내려감
  const placed = useRef(false)
  useLayoutEffect(() => {
    if (!count) return
    if (!placed.current) { placed.current = true; toBottom('auto'); return }
    toBottom()
  }, [count, busy])

  const msgs = session?.messages ?? []
  const last = [...msgs].reverse().find((m) => m.role === 'assistant' && !m.id.startsWith('local-'))
  const chips = busy ? [] : last?.chips ?? []
  const predictions = [...new Set([...(last?.chips ?? []), ...(last?.next?.actions ?? [])])]

  const panelCard = panel && msgs.flatMap((m) => m.cards).find((c) => c.id === panel.cardId)
  const panelSpec = panel ? panelFor(panelCard ?? undefined, panel.key) : null
  const canPanel = firstPanel(msgs)

  return (
    <ChatScreen
      sidebar={sidebar}
      header={<><h1>{session?.title || '새 대화'}</h1>{session?.prKey && <span className="mono muted">{session.prKey}</span>}</>}
      stages={session?.stage ? <StageBar stage={session.stage} live={busy} /> : undefined}
      note={role === 'requester' ? '등록 버튼을 누르기 전에는 ERP에 아무것도 올라가지 않아요.' : '메일 발송과 ERP 전송은 승인한 뒤에만 실행돼요.'}
      chips={chips}
      predictions={predictions}
      working={busy}
      placeholder={busy ? '벤핏이 일하는 동안에도 다음 요청을 쓸 수 있어요' : undefined}
      composerDisabled={busy || !session}
      onSend={send}
      onStop={busy ? stop : undefined}
      panel={panelSpec}
      onClosePanel={() => setPanel(null)}
      onTogglePanel={canPanel ? () => setPanel(panelSpec ? null : canPanel) : undefined}
    >
      {msgs.map((m) => {
        if (m.role === 'user') return <div key={m.id} className="msg-user enter">{m.text}</div>
        if (m.role === 'event') return <div key={m.id} className="msg-event enter">{m.text}</div>
        const isFresh = fresh.current.has(m.id)
        const flowing = isFresh && !flowed.has(m.id)
        const lead = isFresh
          ? <FlowText text={m.text} onTick={follow} onDone={() => { setFlowed((f) => new Set(f).add(m.id)); requestAnimationFrame(() => toBottom()) }} />
          : m.text
        return (
          <div key={m.id} className={`msg-ai enter${m.mascot === 'error' ? ' error' : ''}`}>
            <span className="ai-mark" data-m={m.mascot} aria-hidden="true" />
            <div className="ai-body">
              {m.trace && <TraceSummary trace={m.trace} took={m.took} />}
              {m.text && <p>{lead}</p>}
              {!flowing && (
                <>
                  {m.cards.map((c) => <CardView key={c.id} card={c} busy={busy} panel={panel} onAct={act} onSend={send} onPanel={setPanel} />)}
                  {m.next && m.next.actions.length > 0 && <NextStep question={m.next.question} actions={m.next.actions} busy={busy} onSend={send} />}
                </>
              )}
            </div>
          </div>
        )
      })}
      <div ref={end} aria-live="polite">
        {busy && <WorkLive steps={steps} />}
      </div>
    </ChatScreen>
  )
}
