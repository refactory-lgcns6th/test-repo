import type { ReactNode } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'legal-review', code: '10-D', title: '거래 조건 법률 검토', group: '협상·법률', figma: '230:1095', order: 104 }

// AI 제안과 담당자 판단을 새 색 없이 소제목 글자와 구분선으로 나눔
function Part({ label, divider, children }: { label: string; divider?: boolean; children: ReactNode }) {
  return (
    <section aria-label={label} style={{ display: 'flex', flexDirection: 'column', gap: 12, ...(divider && { paddingTop: 16, borderTop: '1px solid var(--color-border-strong)' }) }}>
      <h4 className="t-meta c-secondary" style={{ margin: 0 }}>{label}</h4>
      {children}
    </section>
  )
}

export default function LegalReview() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, href: to('compare'), current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 법률 근거 검토`}
      chips={[{ label: '협의 조건 다시 확인', href: to('negotiation-terms') }, { label: '견적 비교로 돌아가기', href: to('compare') }]}
    >
      <BotMsg lead="거래 조건을 검토했어요. 계약 유형을 확인하면 검토를 이어갈 수 있어요." mascot="needs-review">
        <Card title="법률 근거 확인 · 판단 보류">
          <Part label="AI 제안">
            <KV rows={[
              ['검토 대상', '공급사 협의 문구와 발송 예정 거래 조건'],
              ['확인한 사실', `견적 수량 ${pr.qty} · 요청 납기와 공급사 납기 응답`],
              ['추가로 필요한 정보', '거래 유형, 적용 계약·조항과 공식 출처'],
              ['현재 결과', '근거 부족 · 판단 보류'],
            ]} />
          </Part>
          <Part label="구매 담당자 판단" divider>
            <p className="t-body" style={{ margin: 0 }}>거래 유형과 적용 조항을 확인한 뒤 구매 담당자가 다음 조치를 결정해요.</p>
          </Part>
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('negotiation-terms')}>협의 조건 다시 확인</Btn>
          <Btn href={to('compare')}>견적 비교로 돌아가기</Btn>
          <Btn href={to('legal-evidence')}>근거 확인된 경우</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
