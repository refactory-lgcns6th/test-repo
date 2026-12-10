import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV, UserMsg } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'rfq-targets', code: '07', title: '견적요청 대상 확인', group: '구매 담당자', figma: '136:18028', order: 70 }

export default function RfqTargets() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적요청`, current: true, prLinked: true, notice: 'check' }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 견적요청`}
      note=""
    >
      <UserMsg>선택한 업체에 견적 요청해 줘</UserMsg>
      <BotMsg lead="메일을 작성하기 전에 품목행과 대상 업체를 확인해 주세요." mascot="awaiting-approval">
        <Card title="견적요청 대상">
          <KV rows={[
            ['관련 PR', `${pr.id} · ${pr.line}`],
            ['요청 품목', `${pr.item} · ${pr.qty}`],
            ['선택 업체', `${quotes.uni.name} ${quotes.uni.code} · ${quotes.grip.name} ${quotes.grip.code}`],
            ['검토 항목', 'PR 품목행 묶음 · 수신자 · 회신 기한'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('rfq-mail-approval')}>이 대상으로 메일 초안 작성</Btn>
          <Btn href={to('vendors')}>업체 선택 수정</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
