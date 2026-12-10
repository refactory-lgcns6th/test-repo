import { useEffect, useRef, useState } from 'react'
import type { ChatMessage, Role, Session, SessionSummary, StreamEvent } from '../../shared/contract'
import { ChatScreen } from '../components/ChatScreen'
import type { SidebarProps } from '../components/Sidebar'
import { BotMsg, NextStep, UserMsg } from '../components/ui'
import { api, hhmm } from './api'
import { CardView, panelFor, type PanelRef } from './cards'
import { FlowText } from './FlowText'
import { StageBar, TraceSummary, WorkLive } from './Work'

type Props = {
  id: string
  role?: Role
  sidebar: SidebarProps
  stampFromList?: string // 사이드바 목록의 updatedAt. 바뀌면 다른 계정·업체 회신 변화로 보고 다시 불러옴
  takePending: (id: string) => string | undefined // 첫 화면에서 넘어온 첫 문장
  onSummary: (s: SessionSummary) => void
  refresh: () => void // 사이드바 세션 목록 다시 불러오기
}

let seq = 0
const local = (role: ChatMessage['role'], text: string, mascot?: ChatMessage['mascot']): ChatMessage =>
  ({ id: `local-${role}-${++seq}`, role, text, cards: [], mascot, at: new Date().toISOString() })

const pre = (text: string) => <span style={{ whiteSpace: 'pre-line' }}>{text}</span>

export function Conversation({ id, role, sidebar, stampFromList, takePending, onSummary, refresh }: Props) {
  const [session, setSession] = useState<Session | null>(null)
  const [busy, setBusy] = useState(false)
  const [steps, setSteps] = useState<string[]>([]) // 이번 답을 만드는 동안 받은 진행 문구
  const [panel, setPanel] = useState<PanelRef | null>(null)
  const end = useRef<HTMLDivElement>(null)
  const busyRef = useRef(false)
  const fresh = useRef(new Set<string>()) // 이 화면에서 방금 도착한 답: 글자를 흘려 보여 줌
  const [flowed, setFlowed] = useState<Set<string>>(new Set())

  // 대화 칸만 스크롤함(scrollIntoView는 창 전체까지 끌어내려서 쓰지 않음)
  const scroller = () => end.current?.closest('.shell-scroll') as HTMLElement | null
  const toBottom = (behavior: ScrollBehavior = 'smooth') => { const el = scroller(); el?.scrollTo({ top: el.scrollHeight, behavior }) }
  // 글자가 흐르는 동안 아래를 보고 있던 사람만 따라 내려 줌
  const follow = () => {
    const el = scroller()
    if (el && el.scrollHeight - el.scrollTop - el.clientHeight < 200) toBottom('auto')
  }
  const append = (m: ChatMessage) => setSession((s) => s && { ...s, messages: [...s.messages, m] })
  const fail = (text: string) => append(local('assistant', text, 'error'))

  const onEvent = (e: StreamEvent) => {
    if (e.type === 'status') setSteps((s) => (s[s.length - 1] === e.text ? s : [...s, e.text]))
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

  const run = async (go: () => Promise<void>) => {
    busyRef.current = true
    setBusy(true)
    setSteps([])
    try { await go() } catch (err) { fail((err as Error).message) }
    busyRef.current = false
    setBusy(false)
  }

  const send = (text: string) => {
    if (busyRef.current || !text.trim()) return
    append(local('user', text))
    run(() => api.send(id, text, onEvent))
  }
  const act = (cardId: string, action: string, payload?: unknown) => {
    if (busyRef.current) return
    run(() => api.act(id, { cardId, action, payload }, onEvent))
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
    return () => { live = false }
  }, [id])

  // 폴링으로 목록의 updatedAt이 바뀌었는데 지금 보내는 중이 아니면 다시 불러옴
  useEffect(() => {
    if (!session || !stampFromList || busyRef.current || stampFromList === session.updatedAt) return
    let live = true
    api.session(id).then((s) => { if (live && !busyRef.current) { setSession(s); markRead(s) } }).catch(() => {})
    return () => { live = false }
  }, [stampFromList])

  const count = session?.messages.length ?? 0
  useEffect(() => { toBottom() }, [count, busy])

  const msgs = session?.messages ?? []
  const last = [...msgs].reverse().find((m) => m.role === 'assistant' && !m.id.startsWith('local-'))
  const chips = last?.chips ?? []
  const predictions = [...new Set([...chips, ...(last?.next?.actions ?? [])])]

  const panelCard = panel && msgs.flatMap((m) => m.cards).find((c) => c.id === panel.cardId)
  const panelSpec = panel ? panelFor(panelCard ?? undefined, panel.key) : null

  return (
    <ChatScreen
      sidebar={sidebar}
      title={session?.title ?? ''}
      workMenu={false}
      headerRight={session?.prKey}
      note={role === 'requester' ? '등록 버튼을 누르기 전에는 ERP에 아무것도 올라가지 않아요.' : undefined}
      chips={chips}
      predictions={predictions}
      composerDisabled={busy || !session}
      onSend={send}
      panel={panelSpec ?? undefined}
      panelShown={!!panelSpec}
      onPanelShownChange={(open) => { if (!open) setPanel(null) }}
      top={session?.stage ? <StageBar stage={session.stage} /> : undefined}
    >
      {msgs.map((m) => {
        if (m.role === 'user') return <UserMsg key={m.id}>{pre(m.text)}</UserMsg>
        if (m.role === 'event') return <p key={m.id} className="t-caption" style={{ margin: 0, textAlign: 'center' }}>{m.text}</p>
        const flowing = fresh.current.has(m.id) && !flowed.has(m.id)
        const lead = fresh.current.has(m.id) ? <FlowText text={m.text} onTick={follow} onDone={() => { setFlowed((f) => new Set(f).add(m.id)); requestAnimationFrame(() => toBottom()) }} /> : pre(m.text)
        const pre_ = m.trace ? <TraceSummary trace={m.trace} took={m.took} /> : undefined
        if (flowing) return <BotMsg key={m.id} pre={pre_} lead={lead} mascot={m.mascot} />
        return (
          <BotMsg key={m.id} pre={pre_} lead={lead} mascot={m.mascot} time={m.at ? hhmm(m.at) : undefined}>
            {m.cards.map((c) => (
              <CardView key={c.id} card={c} busy={busy} panel={panel} onAct={act} onSend={send} onPanel={setPanel} />
            ))}
            {m.next && m.next.actions.length > 0 && (
              <NextStep question={m.next.question} actions={m.next.actions.map((a) => ({ label: a, onClick: () => send(a), disabled: busy }))} />
            )}
          </BotMsg>
        )
      })}
      <div ref={end} aria-live="polite">
        {busy && <WorkLive steps={steps} />}
      </div>
    </ChatScreen>
  )
}
