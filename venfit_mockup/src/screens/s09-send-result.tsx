import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV, UserMsg } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'send-result', code: '09', title: '발송 결과와 회신 관리', group: '구매 담당자', figma: '136:18081', order: 90 }

export default function SendResult() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적요청 회신`, current: true, prLinked: true, notice: 'check' }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 견적요청 회신`}
      note=""
    >
      <UserMsg>견적요청 발송 결과랑 회신 상태 보여 줘</UserMsg>
      <BotMsg lead="발송한 버전과 업체별 회신 상태를 확인했어요.">
        <Card title="발송·회신 현황">
          <KV rows={[
            [`${quotes.uni.name} ${quotes.uni.code}`, '초안 v1 발송 완료 · 견적 회신 도착'],
            [`${quotes.grip.name} ${quotes.grip.code}`, '초안 v2 발송 완료 · 미회신'],
            ['회신 기한', '12월 11일 18:00'],
            ['후속 처리', '발송 직전에 새 회신이 오면 독촉을 생략해요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('compare')}>회신 견적 비교</Btn>
          <Btn href={to('reply-followup')}>미회신 업체 독촉 준비</Btn>
          <Btn href={to('status-actions')}>기한·미회신 조치</Btn>
          <Btn href={to('rfq-mail-approval')}>메일 초안 다시 보기</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
