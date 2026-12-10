import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'status-actions', code: '12', title: '요청 상태별 다음 조치', group: '요청 상태별 조치', figma: '230:1525', order: 120 }

// 상태 이름은 색 없이 글자로만 (업무 진행 상태 팔레트 승인 전). 각 행은 해당 업무 화면으로 이어짐
const rows: [string, string, string][] = [
  ['요청 정보 부족', 'new-request', '누락된 규격·희망 입고일을 확인하고 요청 정보를 보완해요.'],
  ['탐색 중·조건 불충족', 'vendors-states', '진행 중과 결과 없음, 조회 실패를 구분하고 필요하면 조건을 바꿔요.'],
  ['회신 대기·일부 회신', 'reply-deadline', '회신한 견적을 먼저 검토하거나 기한과 미회신 업체를 확인해요.'],
  ['ERP 인계·실패', 'erp-resend', '전송 대상과 접수 상태를 확인하고 실패 항목만 재처리해요.'],
]

export default function StatusActions() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 요청별 다음 조치`}
      chips={[{ label: '회신별 다음 조치', href: to('reply-deadline') }, { label: '추천 상태 확인', href: to('vendors-states') }, { label: 'ERP 접수 확인', href: to('erp-retry') }]}
    >
      <BotMsg lead="현재 상태를 확인하고 필요한 업무를 열어 보세요.">
        <Card title={`${pr.id} · 상태별 조치`}>
          <p className="t-meta c-secondary" style={{ margin: 0 }}>조치가 필요한 경우 해당 업무 화면에서 검토하거나 승인할 수 있어요.</p>
          <KV rows={rows.map(([state, slug, next]) => [<a href={to(slug)}>{state}</a>, next])} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('reply-deadline')}>회신별 다음 조치</Btn>
          <Btn href={to('vendors-states')}>추천 상태 확인</Btn>
          <Btn href={to('erp-retry')}>ERP 접수 확인</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
