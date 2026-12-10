import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV, NextStep, UserMsg } from '../components/ui'
import { buyerPast, people, pr, quotes, rfq, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'pr-detail', code: '13', title: '구매요청 상세', group: '구매 담당자', figma: '', order: 130,
  added: 'BRF-02 · UI-03',
  variants: [{ label: '상세 패널 닫힘', query: 'panel=0' }],
}

// 12월 9일 09:35 기준: 비교는 끝났고 ERP 인계 승인 전
const steps: [string, 'done' | 'now' | 'skip', string][] = [
  ['요청 접수', 'done', '12월 7일 09:12 · ERP 등록'],
  ['업체 추천', 'done', '12월 7일 10:06 · 추천 7곳'],
  ['견적요청', 'done', '12월 7일 · 2곳 발송'],
  ['회신·비교', 'done', '12월 9일 09:30 · 비교표 v1'],
  ['협상', 'skip', '필요 없음 · 조건 충족'],
  ['ERP 인계', 'now', '최종 견적 묶음 준비'],
]
const stepText = { done: '✓ 완료', now: '진행 중', skip: '하지 않음' }

const vendors = [
  { q: quotes.uni, sent: '초안 v1 · 12월 7일', reply: '12월 8일 16:42', quote: `${quotes.uni.goods} · 납기 ${quotes.uni.lead} 확정`, state: 'ERP 전송 대상 · 승인 전' },
  { q: quotes.grip, sent: '초안 v2 · 12월 7일', reply: '12월 9일 08:57', quote: `${quotes.grip.goods} · 납기 ${quotes.grip.lead} 추정`, state: '비교만 · 전송 제외' },
]

export default function PrDetail() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} 견적 비교`}
      headerRight="12월 9일"
      chips={[{ label: '최종 견적 ERP 전송 준비', href: to('final-erp') }, { label: '업무 진행 이력 보기', href: to('work-history', 'tab=history') }, { label: '관련 문서 보기', href: to('work-history', 'tab=docs') }]}
      predictions={['유니진공으로 ERP 전송 준비해 줘', '업무 진행 이력 보여 줘', '관련 문서 보여 줘']}
      panel={{
        title: `${pr.id} 구매요청 상세`,
        body: (
          <>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span className="t-title num">{pr.item} {pr.qty}</span>
              <span className="t-meta c-secondary num">{pr.id} · {pr.line} · {pr.matCode}</span>
            </div>
            <KV rows={[
              ['규격', `${pr.spec} · 모델 ${pr.model}`],
              ['희망 입고일', pr.due],
              ['용도', pr.use],
              ['요청자', `${people.requester.name} · 설비보전팀`],
              ['구매 담당', `${people.buyer.name} · 아산 구매팀`],
              ['ERP 등록', '12월 7일 09:12'],
              ['견적요청', `${rfq.id} · 회신 기한 ${rfq.deadline}`],
            ]} />
            <span className="t-caption num">VDF ERP 구매요청 기준 · 12월 9일 09:35 확인</span>
          </>
        ),
        foot: <><Btn href={to('work-history', 'tab=history')}>업무 진행 이력</Btn><Btn kind="text" href={to('work-history', 'tab=docs')}>관련 문서 및 첨부파일</Btn></>,
      }}
    >
      <UserMsg>{pr.id} 구매요청 상세 보여 줘</UserMsg>
      <BotMsg lead={`${pr.id}은 견적 비교까지 끝났어요. 유니진공 견적을 ERP로 보내는 승인만 남았어요.`} time="09:35">
        <Card title="진행 단계" meta="12월 9일 09:35 기준">
          <ol style={{ listStyle: 'none', margin: 0, padding: 0 }}>
            {steps.map(([name, st, sub], i) => (
              <li key={name} aria-current={st === 'now' ? 'step' : undefined} style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', gap: '4px 16px', padding: '10px 0', borderBottom: i < steps.length - 1 ? '1px solid var(--color-border)' : 0 }}>
                <span className="t-caption num" style={{ width: 16, flex: 'none' }}>{i + 1}</span>
                <span className={st === 'now' ? 't-body-strong' : 't-body'} style={{ width: 96, flex: 'none' }}>{name}</span>
                <span className="t-meta" style={{ width: 72, flex: 'none', fontWeight: st === 'now' ? 600 : 500, color: st === 'skip' ? 'var(--color-text-muted)' : undefined }}>{stepText[st]}</span>
                <span className="t-meta c-secondary num">{sub}</span>
              </li>
            ))}
          </ol>
        </Card>
        <Card title="업체별 진행" meta={`${rfq.id} · 추천 7곳 중 2곳 요청`}>
          <div className="tbl-wrap">
            <table className="tbl num">
              <thead><tr><th>업체</th><th>발송</th><th>회신</th><th>견적 (물품 금액)</th><th>승인</th></tr></thead>
              <tbody>
                {vendors.map((v) => (
                  <tr key={v.q.code}>
                    <td><span className="t-body-strong" style={{ fontSize: 13 }}>{v.q.name}</span> <span className="t-caption">{v.q.code}</span></td>
                    <td>{v.sent}</td>
                    <td>{v.reply}</td>
                    <td>{v.quote}</td>
                    <td>{v.state}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <NextStep
          question="유니진공 견적으로 ERP에 보낼 최종 묶음을 만들까요?"
          actions={[{ label: '최종 견적 묶음 보기', href: to('final-erp') }, { label: '견적 비교 다시 보기', href: to('compare') }]}
        />
      </BotMsg>
    </ChatScreen>
  )
}
