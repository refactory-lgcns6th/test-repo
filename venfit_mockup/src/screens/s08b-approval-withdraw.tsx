import { useState } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, DoneActions, KV, NextStep, UserMsg } from '../components/ui'
import { buyerPast, people, pr, quotes, rfq, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'approval-withdraw', code: '08-B', title: '승인 철회(실행 전)', group: '예외·분기', figma: '', order: 82,
  added: 'RFQ-02 · ST-74',
}

const { uni, grip } = quotes

type Step = 'ask' | 'withdrawn' | 'kept'

export default function ApprovalWithdraw() {
  const [step, setStep] = useState<Step>('ask')

  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 업체 추천`, current: true, prLinked: true, notice: step === 'withdrawn' ? 'check' : undefined }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 업체 추천`}
      headerRight={rfq.id}
      chips={[{ label: '발송 결과 보기', href: to('send-result') }, { label: `${grip.name} 초안 수정`, href: to('rfq-mail-edit') }]}
      predictions={['발송 결과 보여 줘', `${grip.name} 초안 수정할게`]}
    >
      <UserMsg>두 곳 모두 승인</UserMsg>
      <BotMsg lead="두 초안을 승인했어요. 업체별로 차례로 보내요." time="10:24">
        <Card title="견적요청 발송" meta="12월 7일 10:24 승인">
          <KV rows={[
            [`${uni.name} ${uni.code}`, '초안 v1 승인함 · 발송 대기(예약)'],
            [`${grip.name} ${grip.code}`, '초안 v2 승인함 · 발송 대기(예약)'],
          ]} />
          <span className="t-caption">발송이 시작되기 전까지는 승인을 철회할 수 있어요.</span>
        </Card>
      </BotMsg>

      <UserMsg>잠깐, 두 곳 다 승인 철회해 줘</UserMsg>
      <BotMsg lead={`${uni.name}은 이미 보내기 시작해서 철회할 수 없어요. ${grip.name}은 아직 보내기 전이라 철회할 수 있어요.`} mascot={step === 'ask' ? 'awaiting-approval' : 'idle'} time="10:25">
        <Card title="승인 철회 확인" meta="10:25 기준">
          <div className="tbl-wrap">
            <table className="tbl num">
              <thead><tr><th>업체</th><th>초안</th><th>발송 상태</th><th>철회</th></tr></thead>
              <tbody>
                <tr>
                  <td className="t-body-strong" style={{ fontSize: 13 }}>{uni.name}</td>
                  <td>v1</td>
                  <td>10:25 발송 시작</td>
                  <td>철회 불가 · 이력에만 기록</td>
                </tr>
                <tr>
                  <td className="t-body-strong" style={{ fontSize: 13 }}>{grip.name}</td>
                  <td>v2</td>
                  <td>{step === 'withdrawn' ? '발송 보류' : '발송 대기(예약)'}</td>
                  <td>{step === 'withdrawn' ? '철회함' : '철회 가능'}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <span className="t-caption">{uni.name} 철회 요청은 업무 이력에 남겼어요. 보낸 메일은 회신 관리에서 이어서 볼 수 있어요.</span>
          {step === 'ask' && (
            <div className="card-actions">
              <Btn kind="primary" label={`${grip.name} 초안 v2 승인 철회`} onClick={() => setStep('withdrawn')}>{grip.name} 승인 철회</Btn>
              <Btn onClick={() => setStep('kept')}>철회하지 않음</Btn>
            </div>
          )}
          {step === 'withdrawn' && <DoneActions done={`${grip.name} 승인 철회함`} rest={['철회하지 않음']} by={`${people.buyer.name} · 12월 7일 10:25`} />}
          {step === 'kept' && <DoneActions done="철회하지 않음" rest={[`${grip.name} 승인 철회`]} by={`${people.buyer.name} · 12월 7일 10:25`} />}
        </Card>
      </BotMsg>

      {step === 'withdrawn' && (
        <BotMsg lead={`${grip.name} 메일은 보내지 않고 발송 보류로 뒀어요. ${uni.name} 진행은 그대로예요.`} time="10:25">
          <Card title={`${grip.name} · 발송 보류`}>
            <KV rows={[
              ['보류한 초안', 'v2 · 받는 사람 ' + grip.email],
              ['승인 기록', '10:24 승인 → 10:25 철회', '두 기록 모두 이력에 남아요'],
              ['다시 보내려면', '초안을 다시 승인하거나 고친 뒤 새 버전을 승인해요.'],
            ]} />
          </Card>
          <NextStep
            question={`${grip.name}을 어떻게 할까요?`}
            actions={[{ label: '초안 수정', href: to('rfq-mail-edit') }, { label: 'v2 다시 승인', href: to('rfq-mail-approval') }, { label: '견적요청 대상에서 빼기' }]}
          />
        </BotMsg>
      )}
      {step === 'kept' && (
        <BotMsg lead={`승인을 유지했어요. ${grip.name}도 차례가 되면 보내요.`} time="10:25">
          <NextStep question="발송 결과를 볼까요?" actions={[{ label: '발송 결과 보기', href: to('send-result') }]} />
        </BotMsg>
      )}
    </ChatScreen>
  )
}
