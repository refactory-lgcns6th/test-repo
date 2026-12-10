import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV, UserMsg } from '../components/ui'
import { pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'my-requests', code: '04', title: '내 요청 현황과 알림', group: '요청자', figma: '136:17930', order: 40 }

export default function MyRequests() {
  return (
    <ChatScreen
      sidebar={{ persona: 'requester', today: [{ title: `${pr.id} 진행 현황`, current: true, prLinked: true }], past: [{ title: 'PR-1029 정전척 세정 요청' }], newChatHref: to('new-request') }}
      title={`${pr.id} 진행 현황`}
      note=""
    >
      <UserMsg>내 구매요청 진행 상황 보여 줘</UserMsg>
      <BotMsg lead="ERP에 등록된 구매요청의 진행 상황을 확인했어요.">
        <Card title="내 요청 현황">
          <KV rows={[
            ['PR 번호', pr.id],
            ['품목', `${pr.item} · ${pr.line}`],
            ['상태', '구매 담당자 검토 중'],
            ['최근 업데이트', '견적요청 발송 · 알림 1건'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('work-history', 'tab=history')}>등록 내역 보기</Btn>
          <Btn href={to('new-request')}>새 요청 시작</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
