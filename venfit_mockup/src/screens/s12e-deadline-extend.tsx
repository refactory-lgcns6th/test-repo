import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'deadline-extend', code: '12-E', title: '회신 기한 연장 초안 검토', group: '요청 상태별 조치', figma: '248:1287', order: 125 }

export default function DeadlineExtend() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 회신 기한 연장`}
      chips={[{ label: '메일 검토 흐름 보기', href: to('rfq-mail-approval') }, { label: '회신 조치로 돌아가기', href: to('deadline-over') }]}
    >
      <BotMsg lead="연장 안내 초안을 준비했어요. 수신자와 새 기한을 확인해 주세요." mascot="awaiting-approval">
        <Card title={`${quotes.grip.name} 회신 기한 연장 · 초안 v2`}>
          <p className="t-meta c-secondary" style={{ margin: 0 }}>기한이나 본문을 바꾸면 변경된 초안을 다시 검토하고 승인해야 해요.</p>
          <KV rows={[
            ['수신자', `${quotes.grip.name} 견적 담당자`],
            ['기존 회신 기한', '12월 11일 18:00'],
            ['새 회신 기한', '12월 14일 18:00(시연 예시)'],
            ['승인 범위', '현재 버전의 수신자·기한·본문과 첨부를 확인해요. 이 화면은 발송 연결 전이에요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('rfq-mail-approval')}>메일 검토 흐름 보기</Btn>
          <Btn href={to('deadline-over')}>회신 조치로 돌아가기</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
