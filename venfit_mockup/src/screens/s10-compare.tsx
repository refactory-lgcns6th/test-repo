import { useState } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { IconExternal } from '../components/Icons'
import { BotMsg, Card, NextStep, UserMsg } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'compare', code: '10', title: '견적 비교', group: '구매 담당자', figma: '136:17644', order: 100 }

const rows = [
  { q: quotes.uni, replied: '12월 8일 회신', vsDue: '6일 빠름', source: '견적서 p.1', est: false },
  { q: quotes.grip, replied: '12월 9일 회신', vsDue: '4일 빠름', source: '메일 본문 3행', est: true },
]

// 명세 기준 추가(QTE-01 · UI-06): 원본 위치를 누르면 원문과 추출값 위치를 오른쪽 패널에 보임. 원문 문장은 예시
const sources = [
  {
    title: '유니진공 견적 원본',
    doc: '견적서_유니진공_RFQ-20261207-001.pdf · 1쪽',
    received: '12월 8일 16:42 회신 메일 첨부',
    lines: [
      ['1', '품명: 글라스 리프트 핀 (LP-A6120), 알루미나 세라믹 Ø6×120mm'],
      ['2', '수량 20 EA · 단가 98,000원 · 공급가액 1,960,000원'],
      ['3', '부가세 196,000원 · 합계 2,156,000원 · 배송비 별도'],
      ['4', '납기: 2026년 12월 18일 · 결제: 월말 마감 익월 30일 현금'],
      ['5', '최소 주문 수량 10 EA · 견적 유효기간 30일'],
    ],
    extracted: [['단가', '98,000원', '2행'], ['물품 금액', '1,960,000원', '2행'], ['총액', '2,156,000원', '3행'], ['납기', '12월 18일 확정', '4행'], ['결제 조건', quotes.uni.pay, '4행'], ['최소 주문 수량', quotes.uni.moq, '5행']],
  },
  {
    title: '진공그립텍 견적 원본',
    doc: '회신 메일 본문 · Re: 글라스 리프트 핀 견적 요청',
    received: '12월 9일 08:57 회신',
    lines: [
      ['1', '요청하신 LP-A6120 20 EA 견적 드립니다.'],
      ['2', '단가 101,000원(VAT 별도), 총 2,020,000원입니다.'],
      ['3', '납기는 발주 후 7영업일 이내 납품 가능합니다.'],
      ['4', '결제는 납품 후 60일 현금 조건입니다.'],
      ['5', '최소 주문은 30 EA부터 가능합니다.'],
    ],
    extracted: [['단가', '101,000원', '2행'], ['물품 금액', '2,020,000원', '2행'], ['총액', '2,222,000원', '부가세 10% 계산'], ['납기', '12월 20일 추정', '3행 · 영업일 계산'], ['결제 조건', quotes.grip.pay, '4행'], ['최소 주문 수량', quotes.grip.moq, '5행']],
  },
]

export default function Compare() {
  const [basis, setBasis] = useState<'goods' | 'total'>('goods')
  const [src, setSrc] = useState(0)
  const [panel, setPanel] = useState(false)
  const s = sources[src]
  const label = basis === 'goods' ? '물품 금액' : '총액'

  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} 견적 비교`}
      headerRight="12월 9일"
      chips={[{ label: '최종 견적 ERP 전송 준비', href: to('final-erp') }, { label: '진공그립텍에 협상 초안', href: to('negotiation-terms') }, { label: '진공그립텍에 납기 재문의', href: to('reply-followup') }]}
      predictions={['유니진공으로 ERP 전송 준비해 줘', '진공그립텍에 협상 초안 만들어 줘', '진공그립텍에 납기 재문의해 줘']}
      initialTyped="유니진공으로 "
      panelOpen={false}
      panelShown={panel}
      onPanelShownChange={setPanel}
      panelOpenLabel="견적 원본 열기"
      panel={{
        title: s.title,
        body: (
          <>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span className="t-title">{s.doc}</span>
              <span className="t-caption num">{s.received}</span>
            </div>
            <ol className="panel-card" style={{ margin: 0, listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 8 }} aria-label="원문">
              {s.lines.map(([n, line]) => (
                <li key={n} className="t-meta num" style={{ display: 'flex', gap: 12, fontWeight: 400 }}><span className="c-muted" style={{ flex: 'none', width: 16 }}>{n}</span><span>{line}</span></li>
              ))}
            </ol>
            <table className="tbl num">
              <thead><tr><th>추출 항목</th><th>값</th><th>원문 위치</th></tr></thead>
              <tbody>{s.extracted.map(([k, v, w]) => <tr key={k}><td className="c-secondary">{k}</td><td>{v}</td><td className="c-secondary">{w}</td></tr>)}</tbody>
            </table>
          </>
        ),
      }}
    >
      <UserMsg>{pr.id} 견적 비교해 줘</UserMsg>
      <BotMsg lead="회신 2곳을 요청 수량 20 EA 기준으로 비교했어요. 물품 금액은 유니진공이 60,000원 낮고, 납기도 이틀 빨라요." time="09:30">
        <Card
          title={`견적 비교 · ${pr.line}`}
          label="견적 비교"
          meta={
            <span role="group" aria-label="비교 기준" style={{ display: 'inline-flex', gap: 4 }}>
              {(['goods', 'total'] as const).map((b) => (
                <button key={b} type="button" className={`btn ${basis === b ? 'btn-selected' : 'btn-text'}`} aria-pressed={basis === b} onClick={() => setBasis(b)}>
                  {b === 'goods' ? '물품 금액' : '총액'}
                </button>
              ))}
            </span>
          }
        >
          <div className="tbl-wrap">
            <table className="tbl num">
              <thead><tr><th>업체</th><th>단가</th><th>{label} (20 EA)</th><th>납기</th><th>희망일 대비</th><th>결제 · 최소 수량</th><th>원본</th></tr></thead>
              <tbody>
                {rows.map(({ q, replied, vsDue, source, est }, i) => (
                  <tr key={q.code}>
                    <td><span className="t-body-strong" style={{ fontSize: 13, display: 'block' }}>{q.name}</span><span className="t-caption">{q.code} · {replied}</span></td>
                    <td>{q.unit}</td>
                    <td style={i === 0 ? { fontWeight: 600 } : undefined}>{basis === 'goods' ? q.goods : q.total}</td>
                    <td>{q.lead}{est && <span className="t-caption" style={{ display: 'block' }}>추정</span>}</td>
                    <td>{vsDue}</td>
                    <td>{q.pay}<span className="t-caption" style={{ display: 'block' }}>최소 {q.moq}</span></td>
                    <td><button type="button" className="btn-text" style={{ display: 'inline-flex', alignItems: 'center', gap: 4, border: 0, background: 'none', padding: 0, cursor: 'pointer', textDecoration: 'underline', whiteSpace: 'nowrap' }} aria-pressed={panel && src === i} onClick={() => { setSrc(i); setPanel(true) }}>{source} <IconExternal size={12} /></button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            <span className="t-caption num">{basis === 'goods' ? '물품 금액: 단가 × 요청 수량 20 EA, 부가세·배송비 제외' : '총액: 물품 금액에 부가세 10% 포함, 배송비 제외'}</span>
            <span className="t-caption num">추정: 진공그립텍 회신에 날짜 없이 '발주 후 기간'으로 적혀 있어 오늘(12월 9일) 기준 영업일로 계산했어요.</span>
            <span className="t-caption">요청한 2곳 모두 회신했어요. 미회신 없음.</span>
          </div>
        </Card>
        <NextStep
          question="유니진공 견적으로 ERP 전송을 준비할까요?"
          actions={[
            { label: '최종 견적 ERP 전송 준비', href: to('final-erp') },
            { label: '협상 초안 만들기', href: to('negotiation-terms') },
            { label: '재문의', href: to('reply-followup') },
            { label: '수량 불일치 확인', href: to('qty-mismatch') },
          ]}
        />
      </BotMsg>
    </ChatScreen>
  )
}
