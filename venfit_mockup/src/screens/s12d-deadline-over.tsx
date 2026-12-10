import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'deadline-over', code: '12-D', title: '회신 기한 초과와 다음 조치', group: '요청 상태별 조치', figma: '248:1224', order: 124 }

export default function DeadlineOver() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 회신 기한 초과`}
      chips={[{ label: '기한 연장 초안 검토', href: to('deadline-extend') }, { label: '대체 업체 검토', href: to('vendors') }]}
    >
      <BotMsg lead={`${quotes.grip.name}의 회신 기한이 지났어요. 다음 조치를 선택해 주세요.`} mascot="needs-review">
        <Card title="미회신 업체 후속 조치">
          <p className="t-meta c-secondary" style={{ margin: 0 }}>회신한 업체의 견적은 비교할 수 있어요. 아직 회신하지 않은 업체에는 기한 연장이나 재요청을 검토해 주세요.</p>
          <KV rows={[
            ['미회신 업체', `${quotes.grip.name}(${quotes.grip.code})`],
            ['기존 회신 기한', '12월 11일 18:00 · 기한 초과(시연 예시)'],
            ['기한 연장', '새 기한과 수신자를 확인한 뒤 수정된 메일 초안을 승인해요.'],
            ['대체 업체', '업체 추천으로 돌아가 조건을 확인하고 후보를 다시 검토해요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('deadline-extend')}>기한 연장 초안 검토</Btn>
          <Btn href={to('vendors')}>대체 업체 검토</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
