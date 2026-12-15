import { useEffect, useState } from 'react'
import type { Home as HomeData } from '../../shared/contract'
import { ChatScreen } from '../components/ChatScreen'
import type { SidebarProps } from '../components/Sidebar'
import { api, stamp } from './api'
import { BriefList } from './cards'
import { FlowText } from './FlowText'

// 인사의 이름 부분('박민수 님,')만 굵고 진하게, 나머지는 한 단계 옅게 흘려 보여 줌
function Greeting({ text, name }: { text: string; name: string }) {
  const i = name ? text.indexOf(name) : -1
  const comma = i < 0 ? -1 : text.indexOf(',', i)
  if (i !== 0 || comma < 0) return <FlowText text={text} />
  return <><b className="hello-name">{text.slice(0, comma + 1)}</b> <span className="hello-rest"><FlowText text={text.slice(comma + 1).trim()} /></span></>
}

const today = () => new Date().toLocaleDateString('ko-KR', { month: 'long', day: 'numeric', weekday: 'long' })

// 새 대화 첫 화면: 인사 한 줄, 내 차례 목록, 추천 칩과 입력창
export function Home({ sidebar, onStart }: { sidebar: SidebarProps; onStart: (sessionId: string, text: string) => void }) {
  const [home, setHome] = useState<HomeData | null>(null)
  const [at, setAt] = useState('')
  const [error, setError] = useState('')
  const [starting, setStarting] = useState(false)

  useEffect(() => {
    let live = true
    let timer: ReturnType<typeof setTimeout>
    const load = async () => {
      try {
        const data = await api.home()
        if (live) { setHome(data); setAt(new Date().toISOString()) }
      } catch (error) {
        if (live) setError((error as Error).message)
      } finally {
        if (live) timer = setTimeout(load, 5000)
      }
    }
    void load()
    return () => { live = false; clearTimeout(timer) }
  }, [])

  const start = async (text: string) => {
    if (starting || !text.trim()) return
    if (text.startsWith('#/')) { location.hash = text; return } // 알림 행은 기존 대화로 바로 감
    setStarting(true)
    setError('')
    try {
      const s = await api.createSession()
      onStart(s.id, text)
    } catch (e) {
      setError((e as Error).message)
      setStarting(false)
    }
  }

  const buyer = home?.user.role === 'buyer'
  const warn = [
    home && !home.erpOk && 'VDF ERP에 연결하지 못했어요. mock ERP를 먼저 띄워 주세요.',
    home && !home.llmOk && 'Claude API 키가 없어요. ANTHROPIC_API_KEY를 설정해 주세요.',
    error,
  ].filter(Boolean) as string[]

  return (
    <ChatScreen
      sidebar={sidebar}
      header={<span className="top-meta">{today()}</span>}
      home
      note={buyer ? undefined : '등록 버튼을 누르기 전에는 ERP에 아무것도 올라가지 않아요.'}
      chips={home?.chips ?? []}
      predictions={home?.chips ?? []}
      placeholder=""
      composerDisabled={starting}
      onSend={start}
      above={warn.length > 0 && <div className="warn-box" role="status">{warn.map((w) => <p key={w}>{w}</p>)}</div>}
    >
      {home && (
        <>
          <div className="hello enter">
            <span className="ai-mark hello-mark" aria-hidden="true" />
            <h2><Greeting text={home.greeting} name={home.user.name} /></h2>
            <p className="num">{stamp(at)} 기준</p>
          </div>
          {home.items.length > 0 && (
            <section className="todo enter" style={{ animationDelay: '60ms' }}>
              <h3>{buyer ? '내 차례' : '최근 내 요청'}</h3>
              <BriefList items={home.items} busy={starting} onSend={start} />
            </section>
          )}
        </>
      )}
    </ChatScreen>
  )
}
