import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV, UserMsg } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'erp-retry', code: '11-A', title: 'ERP 접수 확인과 재처리', group: '예외·분기', figma: '136:18213', order: 111 }

export default function ErpRetry() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} ERP 접수 확인`, current: true, prLinked: true, notice: 'check' }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} ERP 접수 확인`}
      note=""
    >
      <UserMsg>ERP 접수됐는지 확인해 줘</UserMsg>
      <BotMsg lead="ERP 응답을 받지 못했어요. 기존 접수 결과부터 확인할게요." mascot="needs-review">
        <Card title="ERP 수신 현황">
          <KV rows={[
            ['승인 범위', `${pr.id} · ${pr.line} · ${quotes.uni.name} ${quotes.uni.code}`],
            ['현재 상태', '응답 미확인 · 기존 접수 여부 조회'],
            ['접수 확인', '접수번호와 수신 결과 표시'],
            ['미접수 확인', '실패한 품목행만 다시 전송'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('final-erp')}>기존 접수 결과 확인</Btn>
          <Btn href={to('erp-resend')}>미접수 확인 후 재전송 검토</Btn>
          <Btn href={to('erp-preview')}>견적 변경 시 재승인</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
