import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'reply-before-remind', code: '12-B', title: '독촉 발송 전 회신 도착', group: '요청 상태별 조치', figma: '230:1619', order: 122 }

export default function ReplyBeforeRemind() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 독촉 발송 종료`}
      chips={[{ label: '견적 비교로 이동', href: to('compare') }, { label: '회신 상태 다시 보기', href: to('reply-deadline') }]}
    >
      <BotMsg lead={`독촉 발송 전에 ${quotes.grip.name}의 회신이 도착했어요.`} mascot="completed">
        <Card title="독촉을 종료했어요">
          <p className="t-meta c-secondary" style={{ margin: 0 }}>회신이 확인되어 준비한 독촉 메일의 발송을 취소했어요.</p>
          <KV rows={[
            ['확인 결과', `${quotes.grip.name} · 최신 회신 확인(시연 예시)`],
            ['독촉 메일', '발송하지 않음'],
            ['다음 조치', '새로 도착한 견적을 확인하고 같은 수량 조건으로 비교해요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('compare')}>견적 비교로 이동</Btn>
          <Btn href={to('reply-deadline')}>회신 상태 다시 보기</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
