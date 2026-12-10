import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'negotiation-terms', code: '10-A', title: '협상 조건과 전략 검토', group: '협상·법률', figma: '230:962', order: 101 }

export default function NegotiationTerms() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, href: to('compare'), current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 협상 검토`}
      chips={[{ label: '협상 메일 초안 검토', href: to('negotiation-mail') }, { label: '견적 비교로 돌아가기', href: to('compare') }]}
    >
      <BotMsg lead={`${quotes.grip.name}의 납기를 협의할 수 있어요.`}>
        <Card title="협상 조건과 근거">
          <p className="t-body c-secondary" style={{ margin: 0 }}>비교한 최신 견적과 요청 조건을 바탕으로 조정할 항목을 확인해 주세요.</p>
          <KV rows={[
            ['대상 공급사', `${quotes.grip.name}(${quotes.grip.code}) · 견적 v1`],
            ['협의할 조건', '20 EA 기준으로 입고 예정일을 앞당길 수 있는지 확인'],
            ['비교 근거', `${quotes.uni.name}은 ${quotes.uni.lead} ${quotes.uni.leadNote}. ${quotes.grip.name}은 ${quotes.grip.lead} ${quotes.grip.leadNote}`],
            ['담당자 결정', '공급사와 조건을 확인한 뒤 메일 초안을 검토해요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('negotiation-mail')}>협상 메일 초안 검토</Btn>
          <Btn href={to('compare')}>견적 비교로 돌아가기</Btn>
          <Btn kind="text" href={to('legal-review')}>법률 근거 검토</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
