// Claude 없이 도구·카드 버튼·ERP 연동을 끝까지 돌려 보는 점검. mock ERP(VDF)가 떠 있어야 한다.
// 실행: VENFIT_STORE=/tmp/venfit-check.json VENFIT_REPLY_MS=200 node server/selfcheck.ts
import assert from 'node:assert/strict'
import type { Card, StreamEvent } from '../shared/contract.ts'

process.env.ANTHROPIC_API_KEY = '' // 모델 호출 없이 버튼 처리만 본다
const { USERS } = await import('./api.ts')
const { tools } = await import('./agent.ts')
const { act } = await import('./actions.ts')
const store = await import('./store.ts')

const buyer = USERS.find((u) => u.role === 'buyer')!
const s = store.createSession(buyer.id)
const events: StreamEvent[] = []
const emit = (e: StreamEvent) => events.push(e)
const turn = async (name: string, input: unknown) => {
  const cards: Card[] = []
  const out = await tools[name].run(input, { user: buyer, s, cards, emit })
  const msg = store.addMessage(s, { role: 'assistant', text: name, cards })
  return { out, cards, msg }
}

const vendors = await turn('recommend_vendors', { request_key: 'PR-1043', line_no: 10 })
const vcard = vendors.cards[0] as Extract<Card, { type: 'vendors' }>
assert.equal(vcard.type, 'vendors')
const picked = vcard.rows.filter((r) => r.selected).map((r) => r.code)
assert.deepEqual(picked, ['V14', 'V16'], '단가 낮은 기존 거래처 2곳이 미리 골라져야 함')

const mails = await turn('draft_rfq_mails', { request_key: 'PR-1043', line_no: 10, vendors: picked, due: '12월 11일 (금) 18:00' })
assert.equal(mails.cards.length, 2)
store.syncPending(s)
assert.equal(s.noticeText, '승인 대기 2', '메일 승인 카드 2장이 승인 대기 알림이 돼야 함')
await act(buyer, s, mails.cards[0].id, 'edit', { subject: '수정한 제목', version: 1 }, emit)
assert.equal((store.findCard(s, mails.cards[0].id)!.card as any).version, 2)
await assert.rejects(act(buyer, s, mails.cards[0].id, 'approve', { version: 1 }, emit), /초안이 바뀌었어요/)
s.hold = { reason: '시연용 보류', at: store.now() }
await assert.rejects(act(buyer, s, mails.cards[0].id, 'approve', { version: 2 }, emit), /보류 중이라/)
s.hold = null
for (const c of mails.cards) {
  const card = store.findCard(s, c.id)!.card
  assert.equal(card.type, 'mail')
  await act(buyer, s, card.id, 'approve', { version: card.version }, emit)
}
s.hold = { reason: '업체 회신만 기록', at: store.now() }
await new Promise((r) => setTimeout(r, 1500))
assert.equal(s.messages.filter((message) => message.text.includes('보류 중이라 기록만')).length, 2)
s.hold = null
assert.equal(store.quotes().filter((q) => q.requestKey === 'PR-1043').length, 2, '두 곳 회신이 와야 함')
assert.equal(s.notice, 'reply')
assert.equal(store.requestWork(s).filter((event) => event.kind === 'replied').length, 2)
assert.deepEqual(store.summary(s).stage?.completed, [true, true, true, false, false])

const cmp = await turn('compare_quotes', { request_key: 'PR-1043', line_no: 10 })
assert.equal((cmp.cards[0] as any).rows.length, 2)

const bundle = await turn('prepare_erp_handoff', { request_key: 'PR-1043', line_no: 10, vendors: ['V14', 'V16'], reason: '단가 우위' })
s.hold = { reason: 'ERP 전송 대기', at: store.now() }
await assert.rejects(act(buyer, s, bundle.cards[0].id, 'approve', undefined, emit), /보류 중이라/)
s.hold = null
await act(buyer, s, bundle.cards[0].id, 'approve', undefined, emit)
const result = s.messages.flatMap((m) => m.cards).find((c) => c.type === 'result') as Extract<Card, { type: 'result' }>
assert.ok(result, 'ERP 전송 결과 카드가 있어야 함')
assert.equal(result.tone, 'ok', result.rows.map((row) => row.value).join(' · '))
const receipt = result.rows.find((row) => row.label === '접수번호')?.value
assert.ok(receipt, 'ERP 접수번호가 있어야 함')
assert.deepEqual(store.summary(s).stage?.completed, [true, true, true, true, true])
console.log(`ERP 접수 ${receipt}`)
// 요청자: 확인 카드 → 등록 버튼 → VDF에 PR 생성
const requester = USERS.find((u) => u.role === 'requester')!
const rs = store.createSession(requester.id)
const rcards: Card[] = []
await tools.propose_pr.run({ item_code: 'MAT-100110', qty: 20, need_by: '2026-12-24', equipment: 'TFE 증착기 A', reason: '정기 교체', note: '' }, { user: requester, s: rs, cards: rcards, emit })
store.addMessage(rs, { role: 'assistant', text: 'propose', cards: rcards })
await act(requester, rs, rcards[0].id, 'register', undefined, emit)
assert.match(rs.prKey ?? '', /^PR-\d+$/, 'ERP PR 번호가 붙어야 함')
assert.deepEqual(store.summary(rs).stage?.completed?.slice(0, 2), [true, true])
assert.ok(store.sessionsOf(buyer.id).some((session) => session.prKey === rs.prKey && session.recommendation), '등록된 PR의 추천 세션이 생성돼야 함')
store.syncPending(rs)
assert.equal(rs.notice, undefined, '등록을 마치면 승인 대기 알림이 지워져야 함')
console.log(`PR 등록 ${rs.prKey}`)
console.log('selfcheck ok')
process.exit(0)
