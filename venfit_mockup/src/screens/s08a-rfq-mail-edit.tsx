import { useState, type CSSProperties } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, DoneActions, KV, NextStep, UserMsg } from '../components/ui'
import { buyerPast, people, pr, quotes, rfq, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'rfq-mail-edit', code: '08-A', title: '메일 초안 수정과 새 버전', group: '예외·분기', figma: '', order: 81,
  added: 'RFQ-02 · UI-05',
}

const { grip } = quotes

// 08 진공그립텍 초안 v2와 같은 값
const v2 = {
  to: grip.email,
  subject: `[VDF디스플레이] ${pr.item} 견적 요청 (${rfq.id})`,
  body: `${grip.name} 영업 담당자님께,

안녕하세요. VDF디스플레이 아산 제1공장 구매팀 ${people.buyer.name}입니다. 아래 품목의 견적을 요청드립니다.

품목: ${pr.item} (모델 ${pr.model})
규격: ${pr.spec}
수량: ${pr.qty}
희망 입고일: 2026년 12월 24일
납품처: VDF디스플레이 아산 제1공장

견적서에 단가, 납기, 결제 조건, 최소 주문 수량을 적어 12월 11일(금) 18:00까지 회신 부탁드립니다.

감사합니다.
${people.buyer.name} 드림`,
}
type Draft = typeof v2

const field: CSSProperties = { width: '100%', minHeight: 44, padding: '10px 12px', border: '1px solid var(--color-border-strong)', borderRadius: 'var(--radius-control)', background: 'var(--color-surface-raised)', fontSize: 15, lineHeight: 1.6 }

// 본문은 줄 단위로 비교. 줄이 늘거나 줄면 뒤쪽 줄이 모두 바뀐 것으로 보임
function changes(a: Draft, b: Draft) {
  const out: [string, string][] = []
  if (a.to !== b.to) out.push(['받는 사람', `${a.to} → ${b.to}`])
  if (a.subject !== b.subject) out.push(['제목', b.subject])
  const x = a.body.split('\n'), y = b.body.split('\n')
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    if (x[i] !== y[i]) out.push([`본문 ${i + 1}행`, y[i] === undefined ? '줄 삭제' : y[i] ? `“${y[i]}”` : '빈 줄'])
  }
  return out
}

type Step = 'editing' | 'saved' | 'approved' | 'rejected'

export default function RfqMailEdit() {
  const [draft, setDraft] = useState<Draft>(v2)
  const [step, setStep] = useState<Step>('editing')
  const diff = changes(v2, draft)
  const set = (k: keyof Draft) => (e: { target: { value: string } }) => setDraft({ ...draft, [k]: e.target.value })
  const editing = step === 'editing'

  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 업체 추천`, current: true, prLinked: true, notice: step === 'saved' ? 'wait' : undefined }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 업체 추천`}
      headerRight={rfq.id}
      chips={[{ label: '유니진공 초안 보기', href: to('rfq-mail-approval') }, { label: '승인 철회', href: to('approval-withdraw') }, '수정 취소']}
      predictions={['유니진공 초안 보여 줘', '승인 철회해 줘', '수정 취소해 줘']}
    >
      <UserMsg>{grip.name} 초안 수정할게</UserMsg>
      <BotMsg lead={`${grip.name} 초안 v2를 열었어요. 저장하면 v3가 되고, 다시 승인해야 보내져요.`} time="10:21">
        <Card title={`${grip.name} · 메일 초안 v2 수정`} meta="저장 전">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              <label htmlFor="mail-to" className="t-meta c-secondary">받는 사람</label>
              <input id="mail-to" type="email" style={field} value={draft.to} onChange={set('to')} disabled={!editing} />
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              <label htmlFor="mail-subject" className="t-meta c-secondary">제목</label>
              <input id="mail-subject" type="text" style={field} value={draft.subject} onChange={set('subject')} disabled={!editing} />
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              <label htmlFor="mail-body" className="t-meta c-secondary">본문</label>
              <textarea id="mail-body" rows={16} style={{ ...field, resize: 'vertical' }} value={draft.body} onChange={set('body')} disabled={!editing} />
            </div>
            <KV rows={[['첨부', '품목 사양 요약.pdf', '첨부는 그대로 보내요']]} />
          </div>
          {editing
            ? (
              <div className="card-actions">
                {diff.length ? <Btn kind="primary" onClick={() => setStep('saved')}>v3로 저장</Btn> : <Btn kind="disabled">v3로 저장</Btn>}
                <Btn onClick={() => setDraft(v2)}>되돌리기</Btn>
                {!diff.length && <span className="t-caption" style={{ marginLeft: 8 }}>고친 곳이 없어요</span>}
              </div>
            )
            : <DoneActions done="저장함" rest={['되돌리기']} by={`${people.buyer.name} · 12월 7일 10:23`} />}
        </Card>
      </BotMsg>

      {!editing && (
        <BotMsg lead={`v3로 저장했어요. v2 승인은 쓸 수 없어서 다시 승인해야 보내져요.`} mascot={step === 'saved' ? 'awaiting-approval' : step === 'approved' ? 'completed' : 'idle'} time="10:23">
          <Card title={`${grip.name} · 메일 초안 v3`} meta={step === 'saved' ? '다시 승인 필요' : '12월 7일 10:23 저장'}>
            <KV rows={[
              ['받는 사람', draft.to],
              ['요청 품목', `${pr.id} ${pr.line} · ${pr.qty} · 희망 입고일 ${pr.dueShort}`],
              ['회신 기한', rfq.deadline],
              ['상태', step === 'saved' ? '다시 승인 필요' : step === 'approved' ? '승인함 · 발송 대기' : '거절함 · 발송 보류'],
            ]} />
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, paddingTop: 16, borderTop: '1px solid var(--color-border)' }}>
              <span className="t-body-strong">v2 대비 바뀐 곳 {diff.length}군데</span>
              <KV rows={diff} />
            </div>
            {step === 'saved' && (
              <div className="card-actions">
                <Btn kind="primary" label={`${grip.name} 초안 v3 승인`} onClick={() => setStep('approved')}>승인</Btn>
                <Btn label={`${grip.name} 초안 v3 다시 수정`} onClick={() => setStep('editing')}>수정</Btn>
                <Btn label={`${grip.name} 초안 v3 거절`} onClick={() => setStep('rejected')}>거절</Btn>
              </div>
            )}
            {step === 'approved' && <DoneActions done="승인함" rest={['수정', '거절']} by={`${people.buyer.name} · 12월 7일 10:24`} />}
            {step === 'rejected' && <DoneActions done="거절함" rest={['승인', '수정']} by={`${people.buyer.name} · 12월 7일 10:24`} />}
          </Card>
          {step === 'approved' && (
            <NextStep
              question={`${grip.name} v3를 승인했어요. 승인한 받는 사람·본문·첨부 그대로 보내요.`}
              actions={[{ label: '발송 결과 보기', href: to('send-result') }, { label: '승인 철회', href: to('approval-withdraw') }]}
            />
          )}
          {step === 'rejected' && (
            <NextStep
              question={`${grip.name}에는 보내지 않아요. 유니진공 진행은 그대로예요.`}
              actions={[{ label: '다시 수정', onClick: () => setStep('editing') }, { label: '유니진공 초안 보기', href: to('rfq-mail-approval') }]}
            />
          )}
        </BotMsg>
      )}
    </ChatScreen>
  )
}
