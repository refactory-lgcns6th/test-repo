import { useState, type KeyboardEvent } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Card, UserMsg } from '../components/ui'
import { buyerPast, erpReceipt, people, pr, quotes, rfq, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'work-history', code: '13-A', title: '업무 진행 이력과 관련 문서', group: '구매 담당자', figma: '', order: 131,
  added: 'SYS-03 · OPS-03 · COM-11',
  variants: [{ label: '관련 문서 탭', query: 'tab=docs' }],
}

type Tab = 'history' | 'docs'
const tabs: [Tab, string][] = [['history', '업무 진행 이력'], ['docs', '관련 문서 및 첨부파일']]

// 발송 시각 10:24는 시연 데이터에 없어 정함. 회신 시각은 10 견적 비교의 원본 값
const history: [string, string, string][] = [
  ['12월 7일 09:06', people.requester.name, '구매요청 대화 시작 · 요청 초안 v1 작성'],
  ['12월 7일 09:11', '벤핏', `ERP 품목 조회 · ${pr.matCode} 확인`],
  ['12월 7일 09:12', people.requester.name, `${pr.id} ERP 등록 · ${pr.line}`],
  ['12월 7일 09:58', '벤핏', '동진정밀소재 근거 수집 멈춤 · 사람 확인 요청'],
  ['12월 7일 10:02', '벤핏', '국세청 사업자 상태 확인 · 업체 추천 7곳'],
  ['12월 7일 10:18', '벤핏', `견적요청 메일 초안 작성 · ${quotes.uni.name} v1, ${quotes.grip.name} v2`],
  ['12월 7일 10:24', people.buyer.name, `메일 초안 2건 승인 · ${rfq.id} 발송`],
  ['12월 8일 16:42', quotes.uni.name, '견적 회신 · 견적서 첨부'],
  ['12월 9일 08:57', quotes.grip.name, '견적 회신 · 메일 본문'],
  ['12월 9일 09:30', '벤핏', '견적 비교표 v1 작성 · 20 EA 기준'],
  ['12월 9일 09:42', '벤핏', `최종 견적 묶음 v1 작성 · ${quotes.uni.name}`],
  ['12월 9일 09:43', people.buyer.name, 'ERP 전송 승인'],
  ['12월 9일 09:44', 'VDF ERP', `견적 정보 수신 · 접수번호 ${erpReceipt}`],
]

const docs: [string, string, string][] = [
  ['품목 사양 요약.pdf', '견적요청 첨부', '12월 7일 10:18'],
  [`${quotes.uni.name} 견적요청 메일 v1`, '보낸 메일 원문', '12월 7일 10:24'],
  [`${quotes.grip.name} 견적요청 메일 v2`, '보낸 메일 원문', '12월 7일 10:24'],
  [`견적서_${quotes.uni.name}_${rfq.id}.pdf`, '견적서 · 회신 메일 첨부', '12월 8일 16:42'],
  [`${quotes.grip.name} 회신 메일`, '받은 메일 원문 · 견적 본문', '12월 9일 08:57'],
  ['견적 비교표 v1', '비교 결과', '12월 9일 09:30'],
  [`ERP 전송 내역 ${erpReceipt}`, '최종 견적 묶음 v1 · 수신 결과', '12월 9일 09:44'],
]

const initial = (): Tab => (new URLSearchParams(location.hash.split('?')[1] ?? '').get('tab') === 'docs' ? 'docs' : 'history')

export default function WorkHistory() {
  const [tab, setTab] = useState<Tab>(initial)
  // 탭 2개라 좌우 화살표는 서로 바꾸기만 함
  const onKey = (e: KeyboardEvent) => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return
    const next = tab === 'history' ? 'docs' : 'history'
    setTab(next)
    document.getElementById(`tab-${next}`)?.focus()
  }

  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} 견적 비교`}
      headerRight="12월 9일"
      chips={[{ label: '구매요청 상세 보기', href: to('pr-detail') }, '전송 내역만 보여 줘', { label: '남은 일 브리핑', href: to('briefing') }]}
      predictions={['구매요청 상세 보여 줘', '전송 내역만 보여 줘', '남은 일 브리핑해 줘']}
      note=""
    >
      <UserMsg>{pr.id} 업무 진행 이력 보여 줘</UserMsg>
      <BotMsg lead={`${pr.id}의 업무 기록 ${history.length}건과 관련 문서 ${docs.length}건이에요. ERP 접수까지 끝났어요.`} mascot="completed" time="09:50">
        <Card title={`${pr.id} 업무 기록`} meta="12월 9일 09:50 기준">
          <div role="tablist" aria-label="업무 기록 보기" style={{ display: 'flex', gap: 8 }}>
            {tabs.map(([k, label]) => (
              <button
                key={k}
                id={`tab-${k}`}
                type="button"
                role="tab"
                aria-selected={tab === k}
                aria-controls={`panel-${k}`}
                tabIndex={tab === k ? 0 : -1}
                className={`btn ${tab === k ? 'btn-selected' : 'btn-text'}`}
                onClick={() => setTab(k)}
                onKeyDown={onKey}
              >
                {label}
              </button>
            ))}
          </div>
          <div id={`panel-${tab}`} role="tabpanel" aria-labelledby={`tab-${tab}`} className="tbl-wrap">
            {tab === 'history' ? (
              <table className="tbl num">
                <thead><tr><th>시각</th><th>처리자</th><th>내용</th></tr></thead>
                <tbody>
                  {history.map(([at, who, what]) => (
                    <tr key={at + what}><td style={{ whiteSpace: 'nowrap' }}>{at}</td><td style={{ whiteSpace: 'nowrap' }}>{who}</td><td>{what}</td></tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <table className="tbl num">
                <thead><tr><th>문서</th><th>종류</th><th>시각</th><th><span className="sr-only">열기</span></th></tr></thead>
                <tbody>
                  {docs.map(([name, kind, at]) => (
                    <tr key={name}>
                      <td className="t-body-strong" style={{ fontSize: 13 }}>{name}</td>
                      <td>{kind}</td>
                      <td style={{ whiteSpace: 'nowrap' }}>{at}</td>
                      <td style={{ textAlign: 'right' }}><button type="button" className="btn btn-text" aria-label={`${name} 열기`}>열기</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
          <p className="t-caption" style={{ margin: 0 }}>승인 당시 내용과 원문은 바뀌지 않게 보관해요.</p>
        </Card>
      </BotMsg>
    </ChatScreen>
  )
}
