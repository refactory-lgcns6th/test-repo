import { ChatScreen } from '../components/ChatScreen'
import { IconChevronRight } from '../components/Icons'
import { Btn } from '../components/ui'
import { buyerPast, people, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'briefing', code: '05', title: '구매 브리핑', group: '구매 담당자', figma: '136:17312', order: 50 }

const todo = [
  { title: 'PR-1043 글라스 리프트 핀 20 EA', sub: '새 요청 · 업체 추천 준비됨 · 희망 입고일 12월 24일', action: '업체 추천 보기', href: to('vendors') },
  { title: 'RFQ-20261204-002 회신 기한 오늘 18:00', sub: '3곳 중 2곳 회신 · 1곳 미회신', action: '회신 보기', href: to('send-result') },
  { title: 'PR-1038 ERP 전송 승인 대기', sub: '최종 견적 묶음 v1 · 어제 17:20부터 대기', action: '승인하러 가기', href: to('final-erp') },
]

export default function Briefing() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', past: buyerPast, newChatCurrent: true, newChatHref: to('briefing') }}
      title=""
      workMenu={false}
      center
      note=""
      predictions={['PR-1043 업체 추천 보여 줘', '오늘 회신 기한인 견적요청 정리해 줘', '승인 대기만 모아 줘']}
      chips={[{ label: 'PR-1043 업체 추천 보여 줘', href: to('vendors') }, '오늘 회신 기한인 견적요청 정리해 줘', '승인 대기만 모아 줘']}
    >
      <section style={{ display: 'flex', flexDirection: 'column', gap: 24 }} aria-labelledby="briefing-title">
        <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 16 }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <div className="msg-bot-lead" style={{ alignItems: 'center' }}>
              <img src="/brand/mascot/venfit-mascot-a-idle.svg" alt="" />
              <h2 id="briefing-title" className="t-greeting" style={{ margin: 0 }}>{people.buyer.name} 님, 오늘 볼 일이 3건 있어요</h2>
            </div>
            <p className="t-body c-secondary" style={{ margin: 0 }}>PR-1043 업체 추천이 준비됐어요. 희망 입고일이 가장 가까워서 먼저 보는 걸 권해요.</p>
          </div>
          <Btn href={to('status-actions')}>요청 상태별 조치</Btn>
        </div>
        <ol style={{ listStyle: 'none', margin: 0, padding: 0 }}>
          {todo.map((t, i) => (
            <li key={t.title} style={{ display: 'flex', alignItems: 'center', gap: 16, padding: '16px 0', borderBottom: '1px solid var(--color-border)' }}>
              <span className="t-caption num" style={{ width: 24, flex: 'none' }}>{i + 1}</span>
              <div style={{ flex: '1 1 auto', minWidth: 0, display: 'flex', flexDirection: 'column' }}>
                <span className="t-body-strong num">{t.title}</span>
                <span className="t-meta c-secondary num">{t.sub}</span>
              </div>
              <a className="btn btn-text" href={t.href} style={{ color: 'var(--color-text)' }}>{t.action} <IconChevronRight /></a>
            </li>
          ))}
        </ol>
        <p className="t-caption num" style={{ margin: 0 }}>12월 7일 10:05 기준 · 희망 입고일, 회신 기한, 승인 대기 순</p>
      </section>
    </ChatScreen>
  )
}
