import { useState } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, DoneActions, KV, NextStep, UserMsg } from '../components/ui'
import { buyerPast, people, pr, quotes, rfq, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'send-failed', code: '09-B', title: '메일 발송 실패·결과 확인 중', group: '예외·분기', figma: '', order: 92,
  added: 'RFQ-03 · ST-77',
}

const { uni, grip } = quotes

type Case = 'failed' | 'unknown'
const cases: [Case, string][] = [['failed', '발송 실패'], ['unknown', '결과 확인 중']]

export default function SendFailed() {
  const [c, setC] = useState<Case>('failed')
  const [resent, setResent] = useState(false)
  const pick = (x: Case) => { setC(x); setResent(false) }

  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적요청 회신`, current: true, prLinked: true, notice: resent ? undefined : 'check' }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 견적요청 회신`}
      headerRight={rfq.id}
      chips={[{ label: `${grip.name} 초안 수정`, href: to('rfq-mail-edit') }, { label: '회신 상태 보기', href: to('send-result') }]}
      predictions={[`${grip.name} 초안 수정할게`, '회신 상태 보여 줘']}
      note=""
    >
      <div className="card-actions" role="group" aria-label={`${grip.name} 발송 상태 예시`}>
        {cases.map(([k, l]) => (
          <button key={k} type="button" className={`btn ${c === k ? 'btn-selected' : 'btn-text'}`} aria-pressed={c === k} onClick={() => pick(k)}>{l}</button>
        ))}
      </div>

      <UserMsg>견적요청 발송 결과 보여 줘</UserMsg>
      <BotMsg
        lead={c === 'failed'
          ? `${uni.name}은 보냈고, ${grip.name}은 보내지 못했어요.`
          : `${uni.name}은 보냈고, ${grip.name}은 결과를 아직 확인하고 있어요.`}
        mascot={resent ? 'completed' : 'needs-review'}
        time="10:26"
      >
        <Card title="업체별 발송 결과" meta="12월 7일 10:26 기준">
          <KV rows={[
            [`${uni.name} ${uni.code}`, '초안 v1 발송 완료 · 10:25', '회신 대기 · 기한 ' + rfq.deadline],
            [`${grip.name} ${grip.code}`, resent
              ? '초안 v2 다시 보냄 · 10:27 발송 완료'
              : c === 'failed'
                ? <span className="c-danger">초안 v2 발송 실패 · 수신 서버 응답 없음</span>
                : '초안 v2 결과 확인 중 · 메일 서버의 성공·실패 응답을 기다리는 중',
            resent ? '처음 실패는 이력에 남아요' : c === 'failed' ? '10:25 시도 · 받는 사람 ' + grip.email : '결과가 나오기 전에는 다시 보내지 않아요'],
          ]} />
          <span className="t-caption">{uni.name} 발송 기록은 그대로 두고, {grip.name} 상태만 바꿔요.</span>
          {c === 'failed' && !resent && (
            <div className="card-actions">
              <Btn kind="primary" label={`${grip.name}에만 초안 v2 다시 보내기`} onClick={() => setResent(true)}>{grip.name}만 다시 보내기</Btn>
              <Btn href={to('rfq-mail-edit')}>초안 수정</Btn>
              <Btn>견적요청 대상에서 빼기</Btn>
            </div>
          )}
          {c === 'failed' && resent && <DoneActions done="다시 보냄" rest={['초안 수정', '견적요청 대상에서 빼기']} by={`${people.buyer.name} · 12월 7일 10:27`} />}
          {c === 'unknown' && (
            <div className="card-actions">
              {/* 확인해 보니 실패로 돌아온 경우로 이어 줌 */}
              <Btn kind="primary" onClick={() => pick('failed')}>발송 결과 다시 확인</Btn>
              <Btn href={to('send-result')}>회신 상태 보기</Btn>
            </div>
          )}
        </Card>
        {c === 'failed' && !resent && (
          <p className="t-caption" style={{ margin: 0 }}>
            승인한 v2를 받는 사람·본문·첨부 그대로 보내서 다시 승인하지 않아도 돼요. 내용을 고치면 새 버전으로 다시 승인해야 해요.
          </p>
        )}
        {c === 'unknown' && (
          <p className="t-caption" style={{ margin: 0 }}>같은 메일이 두 번 가지 않도록, 성공인지 실패인지 확인된 뒤에만 다시 보낼 수 있어요.</p>
        )}
        {resent && (
          <NextStep
            question="두 곳 모두 보냈어요. 회신 상태를 볼까요?"
            actions={[{ label: '회신 상태 보기', href: to('send-result') }]}
          />
        )}
      </BotMsg>
    </ChatScreen>
  )
}
