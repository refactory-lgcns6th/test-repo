import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV, UserMsg } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'reply-followup', code: '09-A', title: '독촉·재문의·협상 검토', group: '예외·분기', figma: '136:18135', order: 91,
  variants: [{ label: '상세 패널 닫힘', query: 'panel=0' }],
}

const { grip } = quotes

export default function ReplyFollowup() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 후속 메일`, current: true, prLinked: true }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 후속 메일`}
      note=""
      panel={{
        title: '메일 전문',
        body: (
          <div className="panel-card" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <h3 className="t-title" style={{ margin: 0 }}>메일 전문</h3>
            <KV rows={[
              ['수신자', `${grip.name} 견적 담당`],
              ['제목', `${pr.id} 견적 후속 확인`],
              ['본문', '확정 납기와 견적 조건을 확인해 주세요.'],
              ['승인 기준', '수신자 · 본문 · 첨부 · 버전'],
            ]} />
          </div>
        ),
      }}
    >
      <UserMsg>{grip.name}에 보낼 후속 메일 준비해 줘</UserMsg>
      <BotMsg lead="대상과 보낼 내용을 확인해 주세요. 내용 변경 시 다시 승인해야 해요." mascot="awaiting-approval">
        <Card title="후속 메일 검토">
          <KV rows={[
            ['유형', '독촉 · 재문의 · 협상'],
            ['대상', `${grip.name} ${grip.code}`],
            ['확인할 내용', '회신 여부 · 납기 확정일 · 요청 조건'],
            ['상태', '초안 v1 · 승인 대기'],
          ]} />
        </Card>
        <Card title="실행 판단">
          <KV rows={[
            ['새 회신 도착', '독촉 생략 · 회신 현황 갱신'],
            ['법률 검토', '근거 확인 시 출처 표시 · 근거 부족 시 판단 보류'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary">이 버전 승인</Btn>
          <Btn href={to('send-result')}>회신 현황으로 돌아가기</Btn>
          <Btn href={to('compare')}>견적 비교</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
