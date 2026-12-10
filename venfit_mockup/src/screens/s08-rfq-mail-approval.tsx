import { useState } from 'react'
import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV, NextStep, UserMsg } from '../components/ui'
import { buyerPast, people, pr, quotes, rfq, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = {
  slug: 'rfq-mail-approval', code: '08', title: '업체별 견적요청 메일 승인', group: '구매 담당자', figma: '136:17537', order: 80,
  variants: [{ label: '상세 패널 닫힘', query: 'panel=0' }],
}

const drafts = {
  uni: { name: quotes.uni.name, ver: 'v1', to: `견적 담당 · ${quotes.uni.email}`, mailTo: quotes.uni.email, greet: '견적 담당자님께', note: undefined as string | undefined },
  // 진공그립텍 전문은 피그마에 없어 유니진공 전문과 같은 틀로 채움
  grip: { name: quotes.grip.name, ver: 'v2', to: `영업팀 · ${quotes.grip.email}`, mailTo: quotes.grip.email, greet: '영업 담당자님께', note: 'v1에서 바꿈 (이전 info@vgrip.example) · 다시 승인 필요' },
}
type Key = keyof typeof drafts

const mailBody = (greet: string) => `${greet},

안녕하세요. VDF디스플레이 아산 제1공장 구매팀 ${people.buyer.name}입니다. 아래 품목의 견적을 요청드립니다.

품목: ${pr.item} (모델 ${pr.model})
규격: ${pr.spec}
수량: ${pr.qty}
희망 입고일: 2026년 12월 24일
납품처: VDF디스플레이 아산 제1공장

견적서에 단가, 납기, 결제 조건, 최소 주문 수량을 적어 12월 11일(금) 18:00까지 회신 부탁드립니다.

감사합니다.
${people.buyer.name} 드림`

export default function RfqMailApproval() {
  const [shown, setShown] = useState<Key>('uni')
  const [panelOpen, setPanelOpen] = useState(!new URLSearchParams(location.hash.split('?')[1] ?? '').has('panel'))
  const d = drafts[shown]

  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 업체 추천`, current: true, prLinked: true }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 업체 추천`}
      headerRight={rfq.id}
      chips={[{ label: '두 곳 모두 승인', href: to('send-result') }, '회신 기한 바꾸기', '진공그립텍 전문 보기']}
      predictions={['두 곳 모두 승인해 줘', '회신 기한 바꿔 줘', '진공그립텍 전문 보여 줘']}
      initialTyped="두 곳 모두 "
      panelShown={panelOpen}
      onPanelShownChange={setPanelOpen}
      panel={{
        title: `${d.name} 메일 초안 ${d.ver}`,
        body: (
          <>
            <div style={{ paddingBottom: 24, borderBottom: '1px solid var(--color-border)' }}>
              <KV rows={[
                ['받는 사람', d.mailTo],
                ['보내는 곳', `VDF ERP 메일 · 아산 구매팀 ${people.buyer.name}`],
                ['제목', `[VDF디스플레이] ${pr.item} 견적 요청 (${rfq.id})`],
                ['첨부', '품목 사양 요약.pdf'],
              ]} />
            </div>
            <p className="t-body num" style={{ margin: 0, whiteSpace: 'pre-line' }}>{`${d.name} ${mailBody(d.greet)}`}</p>
            <div style={{ paddingTop: 24, borderTop: '1px solid var(--color-border)', display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span className="t-caption num">초안 {d.ver} · 12월 7일 10:18 작성</span>
              {d.note && <span className="t-caption">{d.note}</span>}
              <span className="t-caption">품목·수량·기한이 {pr.id}과 RFQ 기록과 같아요</span>
            </div>
          </>
        ),
      }}
    >
      <UserMsg>선택한 2곳에 견적 요청해 줘</UserMsg>
      <BotMsg lead={`업체별로 메일 초안을 만들었어요. 각각 승인해야 보내져요. 품목·수량·기한은 ${pr.id} 기록과 맞춰 봤어요.`} mascot="awaiting-approval" time="10:18">
        {(Object.keys(drafts) as Key[]).map((k) => {
          const x = drafts[k]
          return (
            <Card
              key={k}
              title={`${x.name} · 메일 초안 ${x.ver}`}
              linked={k === shown}
              meta={k === shown ? '오른쪽에 전문' : <button type="button" className="btn btn-text" style={{ color: 'var(--color-text)' }} onClick={() => { setShown(k); setPanelOpen(true) }}>전문 보기</button>}
            >
              <KV rows={[
                ['받는 사람', x.to, x.note],
                ['요청 품목', `${pr.id} ${pr.line} · ${pr.qty} · 희망 입고일 ${pr.dueShort}`],
                ['회신 기한', rfq.deadline],
                ['첨부', '품목 사양 요약.pdf'],
              ]} />
              <div className="card-actions">
                <Btn kind="primary" label={`${x.name} 초안 승인`}>승인</Btn>
                <Btn label={`${x.name} 초안 수정`} href={to('rfq-mail-edit')}>수정</Btn>
                <Btn label={`${x.name} 초안 거절`}>거절</Btn>
              </div>
            </Card>
          )
        })}
        <NextStep
          question="두 초안을 모두 승인하고 보낼까요?"
          actions={[{ label: '두 곳 모두 승인', href: to('send-result') }, { label: '회신 기한 바꾸기' }]}
        />
      </BotMsg>
    </ChatScreen>
  )
}
