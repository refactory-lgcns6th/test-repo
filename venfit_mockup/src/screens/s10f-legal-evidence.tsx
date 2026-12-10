import type { ReactNode } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Btn, Card, KV } from '../components/ui'
import { buyerPast, pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'legal-evidence', code: '10-F', title: '법률 검토 근거 확인과 담당자 판단', group: '협상·법률', figma: '248:1413', order: 106 }

// AI 제안과 담당자 판단을 새 색 없이 소제목 글자와 구분선으로 나눔 (s10d와 같은 모양)
function Part({ label, divider, children }: { label: string; divider?: boolean; children: ReactNode }) {
  return (
    <section aria-label={label} style={{ display: 'flex', flexDirection: 'column', gap: 12, ...(divider && { paddingTop: 16, borderTop: '1px solid var(--color-border-strong)' }) }}>
      <h4 className="t-meta c-secondary" style={{ margin: 0 }}>{label}</h4>
      {children}
    </section>
  )
}

const lawSource = '국가법령정보센터 · 하도급거래 공정화에 관한 법률 · 2026년 10월 2일 시행본 기준'
const rulings: { level: '위험' | '주의' | '판단 불가'; article: string; why: string; quote?: string; source: string }[] = [
  {
    level: '주의',
    article: '하도급법 제4조 제2항 제4호',
    why: '협상 메일에 유니진공 견적 금액을 그대로 보여 주면 해당될 수 있어요. 금액 대신 원하는 조건만 적어요.',
    quote: '다른 사업자의 견적 또는 거짓 견적을 내보이는 등의 방법으로 수급사업자를 속이고 이를 이용하여 하도급대금을 결정하는 행위',
    source: lawSource,
  },
  {
    level: '주의',
    article: '하도급법 제4조 제2항 제5호',
    why: '목표 단가는 업체와 합의로 정해야 해요. 초안의 "이 단가로 확정합니다" 문장은 빼는 걸 권해요.',
    quote: '원사업자가 일방적으로 낮은 단가에 의하여 하도급대금을 결정하는 행위',
    source: lawSource,
  },
  {
    level: '판단 불가',
    article: '하도급법 제2조(정의)',
    why: '진공그립텍의 기업 규모 자료가 없어 하도급법 적용 대상인지 판단하지 못했어요. 담당 부서 확인이 필요해요.',
    source: `${lawSource} · 업체 기업 규모 자료 없음`,
  },
]

export default function LegalEvidence() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, href: to('compare'), current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · 법률 검토 근거 확인`}
      chips={[{ label: '최종 업체 검토', href: to('final-vendor') }, { label: '근거 확인으로 돌아가기', href: to('legal-review') }]}
    >
      <BotMsg lead="확인한 거래 자료를 모았어요. 적용 여부와 후속 조치는 담당자가 판단해 주세요." mascot="awaiting-approval">
        <Card title="법률 검토 자료와 판단 범위">
          <p className="t-body c-secondary" style={{ margin: 0 }}>아래는 근거가 갖춰진 경우의 시연 예시예요. 실제 계약 승인이나 법률 판단은 이 화면에서 확정하지 않아요.</p>
          <Part label="AI 제안">
            <KV rows={[
              ['검토한 자료', '거래 조건 확인서 · 협의 초안 v2 · 담당 부서 검토 메모(시연 자료)'],
              ['확인한 쟁점', '변경 조건이 수량·납기·결제 조건에 미치는 영향을 확인'],
            ]} />
            <p className="t-meta" style={{ margin: '8px 0 0' }}>판정 · 위험 0건 · 주의 2건 · 판단 불가 1건</p>
            {/* 명세 기준 추가(QTE-04 · UI-06): 판정과 근거 조문·출처·기준 시점·발췌. 조문은 docs/law_file 원문 */}
            <ul style={{ listStyle: 'none', margin: 0, padding: 0, display: 'flex', flexDirection: 'column', gap: 16 }}>
              {rulings.map((r) => (
                <li key={r.article} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  <span className="t-body-strong" style={{ display: 'flex', gap: 12 }}>
                    <span className={r.level === '위험' ? 'c-danger' : undefined} style={{ flex: 'none', minWidth: 64 }}>{r.level}</span>
                    <span>{r.article}</span>
                  </span>
                  <span className="t-body" style={{ paddingLeft: 76 }}>{r.why}</span>
                  {r.quote && <p className="quote" style={{ paddingLeft: 76 }}>“{r.quote}”</p>}
                  <span className="t-caption" style={{ paddingLeft: 76 }}>{r.source}</span>
                </li>
              ))}
            </ul>
          </Part>
          <Part label="구매 담당자 판단" divider>
            <KV rows={[
              ['담당자 확인', '근거 문서와 확인 시점을 검토하고 필요한 경우 담당 부서에 추가 확인'],
              ['다음 조치', '법률 근거에 변동이 있으면 재검토하고, 견적과 구매 조건이 맞으면 업체 선정 화면으로 이동'],
            ]} />
          </Part>
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('final-vendor')}>최종 업체 검토</Btn>
          <Btn href={to('legal-review')}>근거 확인으로 돌아가기</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
