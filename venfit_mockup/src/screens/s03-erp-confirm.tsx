import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Card, DoneActions, KV, NextStep, UserMsg } from '../components/ui'
import { people, pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'erp-confirm', code: '03', title: 'ERP 품목 확인과 PR 등록', group: '요청자', figma: '136:17238', order: 30 }

export default function ErpConfirm() {
  return (
    <ChatScreen
      sidebar={{ persona: 'requester', today: [{ title: `${pr.id} ${pr.item}`, current: true, prLinked: true }], past: [{ title: 'PR-1029 정전척 세정 요청' }] }}
      title={`${pr.id} ${pr.item}`}
      headerRight="12월 7일"
      chips={[{ label: '새 요청 시작', href: to('new-request') }, { label: 'PR-1043 진행 상황 알려 줘', href: to('my-requests') }, '등록한 내용 다시 보여 줘']}
      predictions={['PR-1043 진행 상황 알려 줘', '새 요청 시작할게요', '등록한 내용 다시 보여 줘']}
      initialTyped="PR-1043 "
      note="등록 버튼을 누르기 전에는 ERP에 아무것도 올라가지 않아요."
    >
      <UserMsg>네, 같은 규격이고 12월 24일까지 필요해요</UserMsg>
      <BotMsg lead={`ERP 품목에서 ${pr.matCode}을 찾았어요. 이 내용으로 구매요청을 등록할까요?`} time="09:11">
        <Card title="ERP 품목 확인" meta="ERP 기준정보 조회 · 09:11">
          <KV rows={[
            ['품목코드', pr.matCode],
            ['품목명', pr.item],
            ['규격', `${pr.spec} · 모델 ${pr.model}`],
            ['수량', pr.qty, '요청 20개, ERP 주문 단위 EA라 환산 없음'],
            ['희망 입고일', pr.due],
            ['용도', pr.use],
          ]} />
          <DoneActions done="등록함" rest={['고치기', '취소']} by={`${people.requester.name} · 12월 7일 09:12`} />
        </Card>
      </BotMsg>
      <BotMsg lead={<><strong>{pr.id}</strong>으로 접수됐어요. 구매 담당 {people.buyer.name} 님께 알렸어요.</>} mascot="completed" time="09:12">
        <Card title="접수 결과">
          <KV rows={[
            ['구매요청', `${pr.id} · ${pr.line}`],
            ['상태', 'ERP 등록 완료'],
            ['등록 시각', '12월 7일 09:12'],
            ['구매 담당', `${people.buyer.name} · 아산 구매팀 (화면·메일로 알림)`],
          ]} />
        </Card>
        <NextStep
          question="업체가 정해지면 이 대화로 알려 드릴게요. 다른 품목도 요청할까요?"
          actions={[{ label: '새 요청 시작', href: to('new-request') }, { label: 'PR-1043 진행 보기', href: to('my-requests') }]}
        />
      </BotMsg>
    </ChatScreen>
  )
}
