import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV, UserMsg } from '../components/ui'
import { buyerPast, pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'vendors-states', code: '06-A', title: '추천 로딩·결과 없음·조회 실패', group: '예외·분기', figma: '136:17977', order: 61 }

export default function VendorsStates() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 업체 추천`, current: true, prLinked: true, notice: 'check' }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 업체 추천`}
      note=""
    >
      <UserMsg>같은 조건으로 후보 더 찾아 줘</UserMsg>
      <BotMsg lead="조회 결과에 따라 다음 행동을 확인해 주세요." mascot="needs-review">
        <Card title="추천 조회 상태">
          <KV rows={[
            ['조회 중', '적용 조건 유지 · 결과를 기다리는 중'],
            ['추천 없음', '조회 완료 · 조건을 만족한 업체 없음'],
            ['조회 실패', '결과 미확정 · 기존 결과와 조건 보존'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary">같은 조건으로 다시 조회</Btn>
          <Btn href={to('vendors')}>기존 추천 보기</Btn>
          <Btn href={to('human-check')}>사람 확인 화면 보기</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
