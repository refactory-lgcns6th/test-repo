import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'erp-resend', code: '12-F', title: 'ERP 미접수 항목 재전송 검토', group: '요청 상태별 조치', figma: '250:1327', order: 126 }

export default function ErpResend() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · ERP 미접수 재처리`}
      chips={[{ label: '변경 견적 재승인', href: to('quote-change') }, { label: 'ERP 접수 조회로 복귀', href: to('erp-retry') }]}
    >
      <BotMsg lead="ERP 응답이 끊겼어요. 기존 접수를 먼저 조회한 뒤 미접수 항목만 다시 검토해요." mascot="needs-review">
        <Card title="ERP 접수 조회와 재처리 범위">
          <p className="t-meta c-secondary" style={{ margin: 0 }}>이미 접수된 항목은 다시 보내지 않아요. 이 화면은 시연 예시이며 재전송을 실행하지 않아요.</p>
          <KV rows={[
            ['기존 접수 확인', `${pr.id} · ${pr.line} · ERP 접수번호 조회`],
            ['재검토할 항목', `미접수로 확인된 ${quotes.uni.name} 최신 견적만 표시`],
            ['승인 검증', '업체·수량·금액 또는 견적 버전이 바뀌면 기존 승인을 사용할 수 없어요.'],
            ['다음 조치', '기존 접수 결과로 돌아가거나, 변경된 견적을 재승인해요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('quote-change')}>변경 견적 재승인</Btn>
          <Btn href={to('erp-retry')}>ERP 접수 조회로 복귀</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
