import { useState } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Card, KV, NextStep, UserMsg, Verdict } from '../components/ui'
import { buyerPast, pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'llm-fallback', code: '06-C', title: 'LLM 장애 시 대체 모델·코드 결과', group: '예외·분기', figma: '', order: 63,
  added: 'SYS-10-E3·E5',
}

// 06과 같은 후보. 판정·거래 이력은 코드 결과, 근거 요약은 모델이 쓴 문장
const fresh: [string, 'ok' | 'unknown', string][] = [
  ['세라원테크', 'ok', '동일 규격 카탈로그 등재, ISO 9001 유효'],
  ['한빛파인세라믹', 'ok', '알루미나 핀 Ø4–Ø8 주문 제작'],
  ['동진정밀소재', 'unknown', '120mm 길이 공급 근거를 못 찾았어요'],
]
const existing: [string, string, 'ok' | 'fail', string, string, string][] = [
  ['유니진공', 'V14', 'ok', '11월 12일', '98,000원', '10일'],
  ['진공그립텍', 'V16', 'ok', '10월 28일', '101,000원', '12일'],
  ['한결세라믹', 'V01', 'ok', '9월 3일', '104,000원', '14일'],
  ['대한진공화학', 'V12', 'fail', '', '', ''],
]

type Mode = 'fallback' | 'down'
const modes: [Mode, string][] = [['fallback', '대체 모델 결과'], ['down', '모든 단계 실패']]

export default function LlmFallback() {
  const [m, setM] = useState<Mode>('fallback')
  const down = m === 'down'
  const later = <span className="c-muted">복구 후 이어서</span>

  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 업체 추천`, current: true, prLinked: true, notice: 'check' }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 업체 추천`}
      headerRight="12월 7일"
      chips={down ? ['지금 다시 시도', { label: '기존 추천 보기', href: to('vendors') }] : [{ label: '선택한 2곳에 견적 요청', href: to('rfq-targets') }, '기본 모델로 다시 추천']}
      predictions={down ? ['지금 다시 시도해 줘', '기존 추천 보여 줘'] : ['선택한 2곳에 견적 요청해 줘', '기본 모델로 다시 추천해 줘']}
    >
      <div className="card-actions" role="group" aria-label="LLM 장애 단계 예시">
        {modes.map(([k, l]) => (
          <button key={k} type="button" className={`btn ${m === k ? 'btn-selected' : 'btn-text'}`} aria-pressed={m === k} onClick={() => setM(k)}>{l}</button>
        ))}
      </div>

      <UserMsg>{pr.id} 업체 추천 보여 줘</UserMsg>
      <BotMsg
        lead={down
          ? 'AI 응답을 받지 못해 코드로 확인한 후보와 판정만 보여 드려요. 요약과 근거 문장은 복구되면 이어서 만들어요.'
          : '추천을 마쳤어요. 기본 모델이 응답하지 않아 대체 모델이 근거 요약을 썼어요. 견적 요청을 승인하기 전에 한 번 더 확인해 주세요.'}
        mascot={down ? 'error' : 'needs-review'}
        time="10:06"
      >
        <Card title="신규 추천 3곳" meta={down ? '코드 결과만 · 공통 업체 DB' : '대체 모델 결과 · 승인 전 다시 확인'}>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead><tr><th style={{ width: 36 }}><span className="sr-only">견적 요청 선택</span></th><th>업체</th><th>판정</th><th>근거 요약</th></tr></thead>
              <tbody>
                {fresh.map(([n, v, why]) => (
                  <tr key={n}>
                    <td><input type="checkbox" aria-label={`${n} 선택`} /></td>
                    <td className="t-body-strong" style={{ fontSize: 13 }}>{n}</td>
                    <td><Verdict v={v} /></td>
                    <td>{down ? later : why}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <Card title="기존 거래처 4곳" meta="ERP 거래 이력 · 코드 결과">
          <div className="tbl-wrap">
            <table className="tbl num">
              <thead><tr><th style={{ width: 36 }}><span className="sr-only">견적 요청 선택</span></th><th>업체</th><th>판정</th><th>최근 거래</th><th>단가</th><th>납기 실적</th></tr></thead>
              <tbody>
                {existing.map(([n, code, v, last, unit, lead], i) => (
                  <tr key={n}>
                    <td><input type="checkbox" defaultChecked={i < 2} aria-label={`${n} 선택`} /></td>
                    <td><span className="t-body-strong" style={{ fontSize: 13 }}>{n}</span> <span className="t-caption">{code}</span></td>
                    <td><Verdict v={v} /></td>
                    {v === 'fail'
                      ? <td colSpan={3} className="c-secondary">{down ? later : '이 품목 거래 이력 없음, 알루미나 세라믹 규격 근거 없음'}</td>
                      : <><td>{last}</td><td>{unit}</td><td>{lead}</td></>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        {down
          ? (
            <>
              <Card title="저장한 작업">
                <KV rows={[
                  ['저장한 단계', '업체 추천 · 후보 목록과 판정까지'],
                  ['남은 일', '근거 요약과 추천 설명 쓰기'],
                  ['다시 시도', '같은 모델 재시도와 대체 모델까지 모두 실패했어요.', '복구되면 이 대화에서 이어서 해요'],
                ]} />
              </Card>
              <NextStep
                question="지금 다시 시도할까요?"
                actions={[{ label: '지금 다시 시도' }, { label: '기존 추천 보기', href: to('vendors') }]}
              />
            </>
          )
          : (
            <>
              <KV rows={[
                ['대체 모델이 쓴 부분', '근거 요약과 추천 설명'],
                ['그대로인 부분', '판정, 국세청 사업자 상태, ERP 거래 이력', '코드로 확인한 값이에요'],
              ]} />
              <NextStep
                question="선택한 유니진공·진공그립텍에 견적요청 메일 초안을 만들까요?"
                actions={[{ label: '선택한 2곳에 견적 요청', href: to('rfq-targets') }, { label: '기본 모델로 다시 추천' }]}
              />
            </>
          )}
      </BotMsg>
    </ChatScreen>
  )
}
