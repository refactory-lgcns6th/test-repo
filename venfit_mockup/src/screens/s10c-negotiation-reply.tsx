import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'negotiation-reply', code: '10-C', title: '협상 회신과 견적 변경', group: '협상·법률', figma: '230:1051', order: 103 }

export default function NegotiationReply() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, href: to('compare'), current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 협상 결과`}
      chips={[{ label: '법률 근거 검토', href: to('legal-review') }, { label: '최종 업체 검토', href: to('final-vendor') }]}
    >
      <BotMsg lead="수정 견적을 받으면 기존 견적과 같은 기준으로 비교해요.">
        <Card title="협상 전후 비교">
          <p className="t-body c-secondary" style={{ margin: 0 }}>프로토타입의 예시 회신입니다. 변경한 견적은 최종 전송 전에 다시 승인해요.</p>
          <KV rows={[
            ['기존 견적 v1', `${quotes.grip.unit}/EA · ${quotes.grip.lead} ${quotes.grip.leadNote}`],
            ['수정 견적 v2', `${quotes.grip.unit}/EA · ${quotes.uni.lead} 확정(예시)`],
            ['비교 기준', `동일 주문 수량 ${pr.qty} · 물품 금액 ${quotes.grip.goods}`],
            ['다음 조치', '법률 근거를 확인하거나 최종 업체를 선택해요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('legal-review')}>법률 근거 검토</Btn>
          <Btn href={to('final-vendor')}>최종 업체 검토</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
