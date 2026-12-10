import { useState } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Card, KV, NextStep, UserMsg } from '../components/ui'
import { pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'erp-item-candidates', code: '03-A', title: 'ERP 품목 후보 여럿·일치 없음·조회 실패', group: '요청자', figma: '', order: 31,
  added: 'INT-02 · ST-27~29',
  variants: [{ label: '일치 없음', query: 'state=none' }, { label: '조회 실패', query: 'state=fail' }],
}

type State = 'many' | 'none' | 'fail'
const states: [State, string][] = [['many', '후보 여럿'], ['none', '일치 없음'], ['fail', '조회 실패']]
const initial = (): State => {
  const q = new URLSearchParams(location.hash.split('?')[1] ?? '').get('state')
  return q === 'none' || q === 'fail' ? q : 'many'
}

// 두 번째 후보(MAT-100112)는 예시 값
const candidates = [
  { code: pr.matCode, model: pr.model, size: 'Ø6×120mm', last: '최근 요청 있음' },
  { code: 'MAT-100112', model: 'LP-A6100', size: 'Ø6×100mm', last: '요청 이력 없음' },
]

const composer: Record<State, { chips: (string | { label: string; href: string })[]; predictions: string[] }> = {
  many: { chips: [{ label: 'MAT-100110이에요', href: to('erp-confirm') }, '120mm짜리예요', '둘 다 아니에요'], predictions: ['MAT-100110이에요', '120mm짜리예요', '둘 다 아니에요'] },
  none: { chips: [{ label: '모델명은 LP-A6120이에요', href: to('erp-confirm') }, '품목코드를 알려 줄게요', '요청 취소'], predictions: ['모델명은 LP-A6120이에요', '품목코드는 ', '요청 취소할게요'] },
  fail: { chips: [{ label: '다시 조회해 줘', href: to('erp-confirm') }, '나중에 다시 할게요'], predictions: ['다시 조회해 줘', '나중에 다시 할게요'] },
}

export default function ErpItemCandidates() {
  const [state, setState] = useState<State>(initial)

  return (
    <ChatScreen
      sidebar={{ persona: 'requester', today: [{ title: '글라스 리프트 핀 요청', current: true, notice: state === 'fail' ? 'check' : undefined }], past: [{ title: 'PR-1029 정전척 세정 요청' }], newChatHref: to('requester-home') }}
      title="글라스 리프트 핀 요청"
      headerRight="12월 7일"
      chips={composer[state].chips}
      predictions={composer[state].predictions}
      note="등록 버튼을 누르기 전에는 ERP에 아무것도 올라가지 않아요."
    >
      <div className="card-actions" role="group" aria-label="화면 상태">
        {states.map(([k, label]) => (
          <button key={k} type="button" className={`btn ${state === k ? 'btn-selected' : 'btn-text'}`} aria-pressed={state === k} onClick={() => setState(k)}>{label}</button>
        ))}
      </div>

      {state === 'many' && (
        <>
          <UserMsg>네, 같은 규격이고 12월 24일까지 필요해요</UserMsg>
          <BotMsg lead="ERP 품목에서 글라스 리프트 핀 후보를 2개 찾았어요. 길이와 모델명이 달라요." time="09:11">
            <Card title="ERP 품목 후보" meta="ERP 기준정보 조회 · 09:11">
              <div className="tbl-wrap">
                <table className="tbl num">
                  <thead><tr><th>품목코드</th><th>모델</th><th>규격</th><th>주문 단위</th><th>최근 요청</th></tr></thead>
                  <tbody>
                    {candidates.map((c) => (
                      <tr key={c.code}>
                        <td className="t-body-strong" style={{ fontSize: 13 }}>{c.code}</td>
                        <td>{c.model}</td>
                        <td>알루미나 세라믹 {c.size}</td>
                        <td>EA</td>
                        <td>{c.last}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="t-caption" style={{ margin: 0 }}>소재·지름·주문 단위는 같고 길이만 120mm와 100mm로 달라요.</p>
            </Card>
            <NextStep
              question="TFE 증착기 A에 쓰는 핀은 어느 쪽인가요?"
              actions={[
                { label: `${pr.matCode} · 120mm`, href: to('erp-confirm'), kind: 'choice' },
                { label: 'MAT-100112 · 100mm', kind: 'choice' },
                { label: '둘 다 아니에요', kind: 'choice' },
              ]}
            />
          </BotMsg>
        </>
      )}

      {state === 'none' && (
        <>
          <UserMsg>모델은 LP-A6210이고 12월 24일까지 필요해요</UserMsg>
          <BotMsg lead="LP-A6210과 일치하는 ERP 품목을 찾지 못했어요. 요청 초안은 그대로 두었어요." mascot="needs-review" time="09:11">
            <Card title="기존 품목 재확인" meta="ERP 기준정보 조회 · 09:11">
              <KV rows={[
                ['찾은 조건', `${pr.item} · 모델 LP-A6210 · 알루미나 세라믹 Ø6×120mm`],
                ['조회 결과', '일치하는 품목코드 없음'],
                ['비슷한 품목', `${pr.matCode} · 모델 ${pr.model}`, '모델명 두 글자 순서만 달라요'],
                ['요청 초안', '초안 v1 보존 · 품목 20 EA · 희망 입고일 12월 24일'],
                ['ERP 등록', '품목코드를 확인할 때까지 보류'],
              ]} />
            </Card>
            <NextStep
              question={`모델명이 ${pr.model}인가요? 아니면 품목코드를 알려 주세요.`}
              actions={[
                { label: `네, ${pr.model}이에요`, href: to('erp-confirm'), kind: 'choice' },
                { label: '품목코드 알려 주기', kind: 'choice' },
              ]}
            />
          </BotMsg>
        </>
      )}

      {state === 'fail' && (
        <>
          <UserMsg>네, 같은 규격이고 12월 24일까지 필요해요</UserMsg>
          <BotMsg lead="ERP 품목 조회 결과를 받지 못했어요. 요청 초안은 그대로 있어요." mascot="error" time="09:11">
            <Card title="ERP 품목 조회 실패" meta="09:11">
              <KV rows={[
                ['조회 조건', `${pr.item} · 모델 ${pr.model} · Ø6×120mm`],
                ['결과', <span className="c-danger">받지 못함 · VDF ERP 응답 없음</span>],
                ['요청 초안', '초안 v1 보존 · 다시 적지 않아도 돼요'],
                ['다시 조회', '실패한 품목 조회만 다시 해요'],
              ]} />
            </Card>
            <NextStep
              question="지금 다시 조회할까요?"
              actions={[{ label: '다시 조회', href: to('erp-confirm') }, { label: '나중에 다시 하기' }]}
            />
          </BotMsg>
        </>
      )}
    </ChatScreen>
  )
}
