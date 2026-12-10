import { ChatScreen } from '../components/ChatScreen'
import { people, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'requester-home', code: '00-B', title: '요청자 첫 화면', group: '요청자', figma: '', order: 15, added: 'SYS-01 · 계획서 p.4' }

// 최근 요청은 예시 값(PR-1029)만 씀. PR-1043은 이 화면 다음(02)에서 만들어짐
const recent = [
  { title: 'PR-1029 정전척 세정 요청', sub: '구매 담당자 견적 비교 중 · 구매 담당 박민수' },
]

export default function RequesterHome() {
  return (
    <ChatScreen
      sidebar={{ persona: 'requester', past: [{ title: 'PR-1029 정전척 세정 요청' }], newChatCurrent: true, newChatHref: to('requester-home') }}
      title=""
      workMenu={false}
      center
      note="등록 버튼을 누르기 전에는 ERP에 아무것도 올라가지 않아요."
      chips={[{ label: '글라스 리프트 핀 20개 필요해요', href: to('new-request') }, 'PR-1029 진행 상황 알려 줘', '지난번 요청한 품목 다시 요청할게요']}
      predictions={['TFE 증착기 A 리프트 핀 교체하려고요. 글라스 리프트 핀 20개 필요해요.', 'PR-1029 진행 상황 알려 줘', '지난번 요청한 품목 다시 요청할게요']}
    >
      <section style={{ display: 'flex', flexDirection: 'column', gap: 24 }} aria-labelledby="home-title">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <div className="msg-bot-lead" style={{ alignItems: 'center' }}>
            <img src="/brand/mascot/venfit-mascot-a-idle.svg" alt="" />
            <h2 id="home-title" className="t-greeting" style={{ margin: 0 }}>{people.requester.name} 님, 어떤 품목이 필요하세요?</h2>
          </div>
          <p className="t-body c-secondary" style={{ margin: 0 }}>품목과 수량, 쓰는 곳만 말씀해 주세요. 구매요청 초안을 만들고 ERP 품목을 찾아 드려요.</p>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          <h3 className="t-meta c-secondary" style={{ margin: 0, paddingBottom: 8, borderBottom: '1px solid var(--color-border)' }}>최근 내 요청</h3>
          <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
            {recent.map((r) => (
              <li key={r.title} style={{ display: 'flex', flexDirection: 'column', padding: '16px 0', borderBottom: '1px solid var(--color-border)' }}>
                <span className="t-body-strong num">{r.title}</span>
                <span className="t-meta c-secondary num">{r.sub}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="t-caption num" style={{ margin: 0 }}>12월 7일 09:05 기준</p>
      </section>
    </ChatScreen>
  )
}
