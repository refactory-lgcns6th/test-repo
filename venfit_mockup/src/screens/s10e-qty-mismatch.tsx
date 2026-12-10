import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'qty-mismatch', code: '10-E', title: '수량 조건 불일치와 합계 보류', group: '협상·법률', figma: '248:1350', order: 105 }

export default function QtyMismatch() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, href: to('compare'), current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 견적 수량 조건 확인`}
      chips={[{ label: '수량 조건 재문의', href: to('rfq-mail-approval') }, { label: '견적 비교로 돌아가기', href: to('compare') }]}
    >
      <BotMsg lead="주문 수량과 한 업체의 최소 주문 수량이 달라요. 같은 조건으로 다시 비교해 주세요." mascot="needs-review">
        <Card title="합계 계산 보류">
          <p className="t-body c-secondary" style={{ margin: 0 }}>조건을 충족하는 견적은 볼 수 있어요. 수량이 맞지 않는 견적은 합계와 최종 추천에서 보류해요.</p>
          <KV rows={[
            ['요청 수량', pr.qty],
            [quotes.uni.name, `${pr.qty} 가능 · ${quotes.uni.unit}/EA · 물품 금액 ${quotes.uni.goods}`],
            [quotes.grip.name, '최소 주문 30 EA(시연 예시) · 물품 금액과 총액 보류'],
            ['다음 조치', `공급사에 ${pr.qty} 가능 여부를 확인하고 새 견적 버전으로 다시 비교해요.`],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('rfq-mail-approval')}>수량 조건 재문의</Btn>
          <Btn href={to('compare')}>견적 비교로 돌아가기</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
