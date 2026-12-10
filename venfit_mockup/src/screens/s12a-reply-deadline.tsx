import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'reply-deadline', code: '12-A', title: '회신 기한과 미회신 조치', group: '요청 상태별 조치', figma: '230:1574', order: 121 }

export default function ReplyDeadline() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 회신 기한과 미회신`}
      chips={[{ label: '발송 전 회신 확인', href: to('reply-before-remind') }, { label: '받은 견적 비교', href: to('compare') }]}
    >
      <BotMsg lead="한 곳이 회신했어요. 미회신 업체의 기한과 다음 행동을 확인해 주세요." mascot="awaiting-approval">
        <Card title="업체별 회신 현황">
          <p className="t-meta c-secondary" style={{ margin: 0 }}>기한이 지나지 않았다면 기다리거나, 확인 후 독촉 메일을 검토할 수 있어요.</p>
          <KV rows={[
            [quotes.uni.name, '회신됨 · 현재 견적 검토 가능'],
            [quotes.grip.name, '미회신 · 12월 11일 18:00까지'],
            [<a href={to('deadline-over')}>기한을 넘긴 경우</a>, '회신 기한을 연장하거나 대체 업체를 검토해요.'],
            ['실행 전 확인', '독촉 발송 직전 회신이 도착하면 발송을 종료해요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('reply-before-remind')}>발송 전 회신 확인</Btn>
          <Btn href={to('compare')}>받은 견적 비교</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
