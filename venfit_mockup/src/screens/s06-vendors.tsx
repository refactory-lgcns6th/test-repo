import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, Evidence, NextStep, UserMsg, Verdict } from '../components/ui'
import { buyerPast, pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'vendors', code: '06', title: '업체 추천과 평가 근거', group: '구매 담당자', figma: '136:17366', order: 60,
  variants: [{ label: '상세 패널 닫힘', query: 'panel=0' }],
}

const fresh: [string, 'ok' | 'unknown', string][] = [
  ['세라원테크', 'ok', '동일 규격 카탈로그 등재, ISO 9001 유효'],
  ['한빛파인세라믹', 'ok', '알루미나 핀 Ø4–Ø8 주문 제작'],
  ['동진정밀소재', 'unknown', '120mm 길이 공급 근거를 못 찾았어요'],
]
const existing: [string, string, 'ok' | 'fail', string, string, string, boolean][] = [
  ['유니진공', 'V14', 'ok', '11월 12일', '98,000원', '10일', true],
  ['진공그립텍', 'V16', 'ok', '10월 28일', '101,000원', '12일', true],
  ['한결세라믹', 'V01', 'ok', '9월 3일', '104,000원', '14일', false],
  ['대한진공화학', 'V12', 'fail', '', '', '', false],
]

export default function Vendors() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 업체 추천`, current: true, prLinked: true }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 업체 추천`}
      headerRight="12월 7일"
      chips={[{ label: '선택한 2곳에 견적 요청', href: to('rfq-targets') }, '조건 추가해 다시 추천', '후보 더 찾기']}
      predictions={['선택한 2곳에 견적 요청해 줘', '납기 12월 18일 이내 조건 추가해서 다시 추천해 줘', '후보 더 찾아 줘']}
      initialTyped="선택한 2곳에 "
      panel={{
        title: '세라원테크 평가 근거',
        body: (
          <>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span className="t-title">신규 추천 · 판정 충족</span>
              <span className="t-meta c-secondary">필수 3개 충족, 1개 미확인이에요.</span>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4, paddingBottom: 24, borderBottom: '1px solid var(--color-border)' }}>
              <span className="t-meta c-secondary">사업자 상태</span>
              <span className="t-body">국세청 계속사업자</span>
              <span className="t-caption num">국세청 사업자 상태 조회 · 12월 7일 10:02</span>
            </div>
            <Evidence title="품목 취급" verdict="ok" quote="“알루미나 세라믹 리프트 핀, Ø4–Ø8, 길이 80–150mm 주문 제작”" source="업체 홈페이지 제품 카탈로그 p.12 · 11월 20일 수집" />
            <Evidence title="소재" verdict="ok" quote="“Al₂O₃ 99.5% 소결체”" source="같은 카탈로그 p.12 · 11월 20일 수집" />
            <Evidence title="품질 인증" verdict="ok" quote="“ISO 9001:2015, 유효기간 2027년 3월”" source="인증기관 공개 DB · 12월 7일 확인" />
            <Evidence title="납기 대응" verdict="unknown" quote="공개 자료에서 찾지 못했어요. 견적요청 회신으로 확인할 수 있어요." />
          </>
        ),
        foot: <><Btn kind="choice">근거 추가 요청</Btn><span className="t-caption">미확인 항목만 다시 찾아요</span></>,
      }}
    >
      <UserMsg>PR-1043 업체 추천 보여 줘</UserMsg>
      <BotMsg lead={`${pr.item} 20 EA의 업체를 두 목록으로 나눴어요. 필수 조건은 알루미나 세라믹 Ø6×120mm 공급과 국세청 계속사업자예요.`} time="10:06">
        <Card title="신규 추천 3곳" meta="기존 거래처 밖 · 공통 업체 DB" linked>
          <div className="tbl-wrap">
            <table className="tbl">
              <thead><tr><th style={{ width: 36 }}><span className="sr-only">견적 요청 선택</span></th><th>업체</th><th>판정</th><th>근거 요약</th></tr></thead>
              <tbody>
                {fresh.map(([n, v, why], i) => (
                  <tr key={n} className={i === 0 ? 'is-focus' : undefined}>
                    <td><input type="checkbox" aria-label={`${n} 선택`} /></td>
                    <td className="t-body-strong" style={{ fontSize: 13 }}>{n}</td>
                    <td><Verdict v={v} /></td>
                    <td><span style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}><span>{why}</span>{i === 0 && <span className="t-meta" style={{ whiteSpace: 'nowrap' }}>근거 보는 중</span>}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <Card title="기존 거래처 4곳" meta="ERP 거래 이력 · 불충족도 표시">
          <div className="tbl-wrap">
            <table className="tbl num">
              <thead><tr><th style={{ width: 36 }}><span className="sr-only">견적 요청 선택</span></th><th>업체</th><th>판정</th><th>최근 거래</th><th>단가</th><th>납기 실적</th></tr></thead>
              <tbody>
                {existing.map(([n, code, v, last, unit, lead, checked]) => (
                  <tr key={n}>
                    <td><input type="checkbox" defaultChecked={checked} aria-label={`${n} 선택`} /></td>
                    <td><span className="t-body-strong" style={{ fontSize: 13 }}>{n}</span> <span className="t-caption">{code}</span></td>
                    <td><Verdict v={v} /></td>
                    {v === 'fail'
                      ? <td colSpan={3} className="c-secondary">이 품목 거래 이력 없음, 알루미나 세라믹 규격 근거 없음</td>
                      : <><td>{last}</td><td>{unit}</td><td>{lead}</td></>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <p className="t-caption num" style={{ margin: 0 }}>국세청 계속사업자 확인 12월 7일 10:02 · 휴·폐업 업체는 목록에서 뺐어요</p>
        <NextStep
          question="선택한 유니진공·진공그립텍에 견적요청 메일 초안을 만들까요?"
          actions={[{ label: '선택한 2곳에 견적 요청', href: to('rfq-targets') }, { label: '조건 추가해 다시 추천' }, { label: '후보 더 찾기' }]}
        />
      </BotMsg>
    </ChatScreen>
  )
}
