import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Card, KV, NextStep, UserMsg } from '../components/ui'
import { people, pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'no-permission', code: '00-D', title: '권한 없음', group: '공통', figma: '', order: 17, added: 'SYS-02-E2 · ST-03·04 · INT-06-E2' }

export default function NoPermission() {
  return (
    <ChatScreen
      sidebar={{ persona: 'requester', today: [{ title: `${pr.id} 진행 현황`, current: true, prLinked: true }], past: [{ title: 'PR-1029 정전척 세정 요청' }], newChatHref: to('requester-home') }}
      title={`${pr.id} 진행 현황`}
      headerRight="12월 9일"
      chips={[{ label: 'PR-1043 진행 상황 알려 줘', href: to('my-requests') }, { label: '새 요청 시작', href: to('new-request') }]}
      predictions={['PR-1043 진행 상황 알려 줘', '새 요청 시작할게요']}
      note=""
    >
      <UserMsg>PR-1043 견적 비교 보여 줘</UserMsg>
      <BotMsg lead="권한이 없는 작업이에요. 견적 비교는 구매 담당자만 볼 수 있어요." mascot="needs-review" time="10:12">
        <Card title="볼 수 있는 범위" meta="회사 계정 권한 기준">
          <KV rows={[
            ['볼 수 있어요', `내 구매요청 ${pr.id}의 진행 상태와 ERP 등록 내역`],
            ['볼 수 없어요', '업체별 견적 금액, 비교표, 업체와 주고받은 메일'],
            ['요청한 작업', '실행하지 않았어요. 기존 기록은 그대로예요.'],
            ['문의', `구매 담당 ${people.buyer.name} · 아산 구매팀`],
          ]} />
        </Card>
        <NextStep
          question={`대신 ${pr.id} 진행 현황을 보여 드릴까요?`}
          actions={[{ label: `${pr.id} 진행 현황 보기`, href: to('my-requests') }, { label: '새 요청 시작', href: to('new-request') }]}
        />
      </BotMsg>
    </ChatScreen>
  )
}
