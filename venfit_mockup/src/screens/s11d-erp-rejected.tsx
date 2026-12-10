import { useState } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, DoneActions, KV, NextStep, UserMsg } from '../components/ui'
import { buyerPast, erpReceipt, people, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'erp-rejected', code: '11-D', title: 'ERP 명시적 거절', group: '예외·분기', figma: '', order: 114,
  added: 'HOF-04-E1 · ST-115·116',
}

const { uni, grip } = quotes

// 최종 묶음은 유니진공 한 곳이라, 같은 전송 안에서 견적 헤더는 받고 품목행만 거절된 경우로 그림
type Step = 'review' | 'approved' | 'rejected'

export default function ErpRejected() {
  const [step, setStep] = useState<Step>('review')
  const done = step === 'approved'

  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true, notice: done ? undefined : 'check' }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} 견적 비교`}
      headerRight="12월 9일"
      chips={done ? [{ label: '남은 일 브리핑', href: to('briefing') }, '전송 내역 보기'] : ['ERP 거절 원문 보기', { label: '최종 견적 묶음 v1 보기', href: to('final-erp') }]}
      predictions={done ? ['남은 일 브리핑해 줘', '전송 내역 보여 줘'] : ['ERP 거절 원문 보여 줘', '최종 견적 묶음 v1 보여 줘']}
    >
      <UserMsg>ERP 전송 결과 알려 줘</UserMsg>
      <BotMsg lead="VDF ERP가 품목행 10을 받지 않았어요. 받은 부분은 그대로 두고, 거절된 품목행만 고쳐서 다시 보내요." mascot="needs-review" time="09:44">
        <Card title="ERP 전송 결과" meta="최종 견적 묶음 v1 · 09:44">
          <div className="tbl-wrap">
            <table className="tbl num">
              <thead><tr><th>업체</th><th>전송 항목</th><th>ERP 결과</th><th>접수번호·사유</th></tr></thead>
              <tbody>
                <tr>
                  <td className="t-body-strong" style={{ fontSize: 13 }}>{uni.name}</td>
                  <td>견적 헤더 · RFQ 연결</td>
                  <td>✓ 수신</td>
                  <td>{erpReceipt}</td>
                </tr>
                <tr>
                  <td className="t-body-strong" style={{ fontSize: 13 }}>{uni.name}</td>
                  <td>{pr.line} · {pr.matCode}</td>
                  <td>{done ? '✓ 수신' : <span className="c-danger">× 거절</span>}</td>
                  <td>{done ? `${erpReceipt} · 09:48` : '가격 단위 불일치'}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <KV rows={[
            ['ERP 거절 원문', '“품목행 10 가격 단위 불일치 (구매 정보 10 EA, 요청 1 EA)”'],
            ['원인', `${uni.name}·${pr.matCode} 구매 정보의 가격 단위는 10 EA인데, 1 EA 단가 ${uni.unit}로 보냈어요.`],
            ['받은 부분', `견적 헤더와 접수번호 ${erpReceipt}는 유지해요. 다시 보내지 않아요.`],
          ]} />
          <span className="t-caption">전체를 받기 전이라 인계 완료로 바꾸지 않았어요.</span>
        </Card>
      </BotMsg>

      <BotMsg lead="가격 단위를 ERP 기준으로 바꾼 새 묶음 v2예요. 보내는 내용이 바뀌어 다시 승인해야 보내요." mascot={step === 'review' ? 'awaiting-approval' : done ? 'completed' : 'idle'} time="09:46">
        <Card title={`최종 견적 묶음 v2 · ${pr.id}`} meta="v1 대비 품목행 10 단가 표기만 바뀜">
          <KV rows={[
            [pr.line, `${pr.item} ${pr.qty}`],
            ['업체', `${uni.name} (${uni.code}) · 12월 8일 회신본`],
            ['단가', '980,000원 / 10 EA', `v1: ${uni.unit} / 1 EA · 1 EA 기준 값은 같아요`],
            ['물품 금액', uni.goods, 'v1과 같아요'],
            ['납기', `${uni.lead} ${uni.leadNote}`],
            ['보낼 범위', `${pr.line}만 · 견적 헤더는 이미 받아서 빼요`],
          ]} />
          {step === 'review' && (
            <div className="card-actions">
              <Btn kind="primary" label="최종 견적 묶음 v2 승인" onClick={() => setStep('approved')}>승인</Btn>
              <Btn label="최종 견적 묶음 v2 수정">수정</Btn>
              <Btn label="최종 견적 묶음 v2 거절" onClick={() => setStep('rejected')}>거절</Btn>
            </div>
          )}
          {done && <DoneActions done="승인함" rest={['수정', '거절']} by={`${people.buyer.name} · 12월 9일 09:47`} />}
          {step === 'rejected' && <DoneActions done="거절함" rest={['승인', '수정']} by={`${people.buyer.name} · 12월 9일 09:47`} />}
        </Card>
        {step === 'review' && <span className="t-caption">{grip.name} 견적은 v1과 같이 비교만 하고 보내지 않아요.</span>}
      </BotMsg>

      {done && (
        <BotMsg lead={`${pr.line}을 다시 보냈고 ERP가 받았어요. 승인한 범위를 모두 받아 인계 완료예요.`} mascot="completed" time="09:48">
          <NextStep
            question={`요청자 ${people.requester.name} 님께도 알렸어요. 남은 일을 볼까요?`}
            actions={[{ label: '남은 일 브리핑', href: to('briefing') }, { label: '전송 내역 보기' }]}
          />
        </BotMsg>
      )}
      {step === 'rejected' && (
        <BotMsg lead={`v2를 보내지 않았어요. ${pr.line}은 정정 대기로 남고, 받은 견적 헤더는 그대로예요.`} time="09:47">
          <NextStep
            question="어떻게 정정할까요?"
            actions={[{ label: '다시 검토', onClick: () => setStep('review') }, { label: 'ERP 접수 확인', href: to('erp-retry') }]}
          />
        </BotMsg>
      )}
    </ChatScreen>
  )
}
