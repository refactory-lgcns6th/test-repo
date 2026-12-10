import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'negotiation-mail', code: '10-B', title: '협상 메일 초안 승인', group: '협상·법률', figma: '230:1007', order: 102 }

export default function NegotiationMail() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, href: to('compare'), current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 협상 메일`}
      chips={[{ label: '승인 후 회신 상태 보기', href: to('negotiation-reply') }, { label: '조건 다시 검토', href: to('negotiation-terms') }]}
    >
      <BotMsg lead="협상 메일 초안을 준비했어요. 수신자와 조건을 확인해 주세요." mascot="awaiting-approval">
        <Card title={`${quotes.grip.name} 협상 메일 · v1`}>
          <p className="t-body c-secondary" style={{ margin: 0 }}>메일을 수정하면 새 버전의 발송 승인이 필요해요.</p>
          <KV rows={[
            ['수신자', `${quotes.grip.name} 견적 담당자`],
            ['제목', `${pr.id} 납기 조건 협의`],
            ['본문', `20 EA 기준으로 ${quotes.uni.lead}까지 입고 가능한지 알려 주세요.`],
            ['발송 승인', '승인 대상은 현재 표시한 수신자·본문·첨부 버전이에요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('negotiation-reply')}>승인 후 회신 상태 보기</Btn>
          <Btn href={to('negotiation-terms')}>조건 다시 검토</Btn>
          <Btn kind="text" href={to('legal-review')}>법률 근거 검토</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
