import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'quote-change', code: '12-C', title: '견적 변경 시 재승인', group: '요청 상태별 조치', figma: '230:1661', order: 123 }

export default function QuoteChange() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 전송 승인 다시 확인`}
      chips={[{ label: '인계 예정 정보 확인', href: to('erp-preview') }, { label: '견적 다시 비교', href: to('compare') }]}
    >
      <BotMsg lead="승인 때 확인한 견적과 현재 견적의 버전이 달라요." mascot="needs-review">
        <Card title="견적 변경 · ERP 전송 보류">
          <p className="t-meta c-secondary" style={{ margin: 0 }}>최신 버전의 업체·금액·납기를 다시 검토하고 승인해 주세요.</p>
          <KV rows={[
            ['승인한 버전', '예시 견적 v1'],
            ['현재 버전', '예시 견적 v2 · 공급사 회신 반영'],
            ['처리 상태', '기존 승인으로는 ERP에 전송할 수 없어요.'],
            ['다음 조치', '최신 견적을 다시 비교하거나 인계 예정 정보를 확인해요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('erp-preview')}>인계 예정 정보 확인</Btn>
          <Btn href={to('compare')}>견적 다시 비교</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
