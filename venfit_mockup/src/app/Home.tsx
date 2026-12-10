import { useEffect, useState } from 'react'
import type { Home as HomeData } from '../../shared/contract'
import { ChatScreen } from '../components/ChatScreen'
import type { SidebarProps } from '../components/Sidebar'
import { api, stamp } from './api'
import { BriefList } from './cards'
import { FlowText } from './FlowText'

// 새 대화 첫 화면: 구매 담당자는 05 브리핑, 요청자는 00-B 모양
export function Home({ sidebar, onStart }: { sidebar: SidebarProps; onStart: (sessionId: string, text: string) => void }) {
  const [home, setHome] = useState<HomeData | null>(null)
  const [at, setAt] = useState('')
  const [error, setError] = useState('')
  const [starting, setStarting] = useState(false)

  useEffect(() => {
    let live = true
    api.home().then((h) => { if (live) { setHome(h); setAt(new Date().toISOString()) } }).catch((e: Error) => live && setError(e.message))
    return () => { live = false }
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
      title=""
      workMenu={false}
      center
      note={buyer ? '' : '등록 버튼을 누르기 전에는 ERP에 아무것도 올라가지 않아요.'}
      chips={home?.chips ?? []}
      predictions={home?.chips ?? []}
      composerDisabled={starting}
      onSend={start}
      above={warn.length > 0 && (
        <div role="status" style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          {warn.map((w) => <p key={w} className="t-meta c-danger" style={{ margin: 0 }}>{w}</p>)}
        </div>
      )}
    >
      {home && (
        <section style={{ position: 'relative', isolation: 'isolate', display: 'flex', flexDirection: 'column', gap: 24 }} aria-labelledby="home-title">
          <div className="home-aurora" aria-hidden="true" />
          <div className="msg-bot-lead" style={{ alignItems: 'center' }}>
            <img src="/brand/mascot/venfit-mascot-a-idle.svg" alt="" />
            <h2 id="home-title" className="t-greeting" style={{ margin: 0 }}><FlowText text={home.greeting} /></h2>
          </div>
          {home.items.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column' }}>
              {!buyer && <h3 className="t-meta c-secondary" style={{ margin: 0, paddingBottom: 8, borderBottom: '1px solid var(--color-border)' }}>최근 내 요청</h3>}
              <BriefList items={home.items} numbered={buyer} busy={starting} onSend={start} />
            </div>
          )}
          <p className="t-caption num" style={{ margin: 0 }}>{stamp(at)} 기준</p>
        </section>
      )}
    </ChatScreen>
  )
}
