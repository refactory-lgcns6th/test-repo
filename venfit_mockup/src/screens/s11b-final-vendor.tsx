import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'final-vendor', code: '11-B', title: '최종 공급사 추천과 선정', group: '예외·분기', figma: '230:1139', order: 112 }

const { uni, grip } = quotes

export default function FinalVendor() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 최종 업체 검토`}
      chips={[{ label: '유니진공 선택·미리보기', href: to('erp-preview') }, { label: '업체 평가 근거 보기', href: to('vendors') }]}
    >
      <BotMsg lead="조건을 충족한 업체의 견적을 확인하고 최종 업체를 선택해 주세요.">
        <Card title="최종 공급사 추천">
          <p className="t-meta c-secondary" style={{ margin: 0 }}>요청 납기와 같은 주문 수량을 기준으로 최신 견적을 비교했어요.</p>
          <KV rows={[
            ['AI 추천', `${uni.name}(${uni.code}) · ${pr.qty} · ${uni.goods} · ${uni.lead} ${uni.leadNote}`],
            ['비교 업체', `${grip.name}(${grip.code}) · ${pr.qty} · ${grip.goods} · 수정 견적 v2`],
            ['거래 이력·리스크', '업체 평가 근거에서 기존 거래 정보와 미확인 항목을 확인'],
            ['담당자 선택', '견적과 근거를 검토한 뒤 ERP에 넘길 업체를 선택해요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('erp-preview')}>유니진공 선택·미리보기</Btn>
          <Btn href={to('vendors')}>업체 평가 근거 보기</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
