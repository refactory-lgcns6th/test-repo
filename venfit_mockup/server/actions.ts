// 카드 버튼 처리: 쓰기 동작(ERP 등록·메일 발송·ERP 전송)은 여기서만 일어난다. 끝나면 결과를 모델에 알려 다음 말을 잇게 한다.
import type { Card, User } from '../shared/contract.ts'
import { mmdd, runTurn, tools, won, type Emit } from './agent.ts'
import { addMessage, addOutbox, addQuote, findCard, findSession, newId, now, outbox, quotes, replaceCard, recordWork, save, setNotice, type StoredSession } from './store.ts'
import { ErpError, vdf, VDF_WEB } from './vdf.ts'
import { BUYER } from './accounts.ts'
import { queueRecommendation } from './recommendations.ts'
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const vendorDb = JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), 'data', 'vendor-db.json'), 'utf8'))
const REPLY_MS = Number(process.env.VENFIT_REPLY_MS ?? 20000) // 업체 회신이 오기까지 걸리는 시간(시연용)
const hhmm = () => new Date().toTimeString().slice(0, 5)
const pending = (s: StoredSession) => ((s.context as any).pending ??= {}) as Record<string, any>
type Done = { action: string; label: string; by: string; at: string }

export async function act(user: User, s: StoredSession, cardId: string, action: string, payload: any, emit: Emit) {
  const hit = findCard(s, cardId)
  if (!hit) throw new Error('카드를 찾지 못했어요.')
  const { msg, card } = hit
  if (action === 'approve' && (card.type === 'mail' || card.type === 'bundle')) {
    if (user.role !== 'buyer') throw new Error('구매 담당자만 승인할 수 있어요.')
    if (s.hold) throw new Error('보류 중이라 보낼 수 없어요.')
  }
  const changingSelection = card.type === 'vendors' && !!card.done && action === 'rfq'
  const editingSent = card.type === 'mail' && card.status === 'sent' && action === 'edit'
  if ('done' in card && card.done && !changingSelection && !editingSent) throw new Error('이미 처리한 카드예요.')
  if (!('actions' in card) || !card.actions.some((button) => button.id === action)) throw new Error('처리할 수 없는 버튼이에요.')
  const label = ({ register: '등록함', edit: '고치기', cancel: '취소함', rfq: '업체 선택함', approve: '승인함', reject: '거절함', stop: '종료함', continue: '계속 진행함' } as Record<string, string>)[action] ?? action
  const done: Done = { action, label, by: user.name, at: hhmm() }
  const update = (c: Card) => { replaceCard(s, msg.id, c); emit({ type: 'card', messageId: msg.id, card: c }) }
  const event = (text: string) => emit({ type: 'message', message: addMessage(s, { role: 'event', text, cards: [] }) })
  const p = pending(s)[cardId]

  if (card.type === 'erp_item') {
    if (action === 'register') {
      try {
        const pr = await vdf.createPr(user, p)
        update({ ...card, done })
        s.context.requestKey = pr.request_key
        s.prKey = pr.request_key
        s.title = `${pr.request_key} ${pr.lines[0]?.item_name ?? ''}`.trim()
        recordWork(s, { kind: 'registered', label: `${pr.request_key} ERP 등록`, cardId })
        queueRecommendation(pr.request_key, pr.title)
        event(`${user.name} 님이 '등록'을 눌렀어요.`)
        return runTurn(user, s, `[화면 조작] 사용자가 등록을 눌러 ERP에 ${pr.request_key}(품목행 ${pr.lines.map((l) => l.line_no).join(', ')}, 상태 ${pr.status.label})로 등록됐어요. 구매 담당 박민수 님께는 브리핑으로 알려져요. 접수 결과를 짧게 알리고 다음 할 일을 제안해 주세요.`, emit)
      } catch (e) {
        const dup = e instanceof ErpError && e.status === 409 ? (e.body as any)?.error?.request_key : undefined
        if (dup) {
          s.prKey = dup
          s.context.requestKey = dup
          update({ ...card, done })
          if (!s.work?.some((entry) => entry.kind === 'registered' && entry.prKey === dup)) {
            recordWork(s, { kind: 'registered', label: `${dup} ERP 등록`, cardId })
          }
          queueRecommendation(dup)
          return runTurn(user, s, `[화면 조작] 같은 요청이 이미 ${dup}로 등록돼 있어요. 그 번호로 이어서 안내해 주세요.`, emit)
        }
        throw e
      }
    }
    update({ ...card, done })
    return runTurn(user, s, action === 'edit' ? '[화면 조작] 사용자가 고치기를 눌렀어요. 무엇을 고칠지 물어봐 주세요.' : '[화면 조작] 사용자가 취소를 눌렀어요. ERP에는 아무것도 올라가지 않았어요.', emit)
  }

  if (card.type === 'vendors') {
    if (user.role !== 'buyer') throw new Error('구매 담당자만 업체를 선택할 수 있어요.')
    const requested = Array.isArray(payload?.selected) ? payload.selected : card.rows.filter((r) => r.selected).map((r) => r.code)
    const selected = card.rows.filter((r) => r.selectable && requested.includes(r.code)).map((r) => r.code)
    if (!selected.length && !changingSelection) throw new Error('업체를 하나 이상 골라 주세요.')
    const previous = card.rows.filter((row) => row.selected).map((row) => row.code)
    const newCodes = changingSelection ? selected.filter((code) => !previous.includes(code)) : selected
    const drafts: Card[] = []
    if (newCodes.length) {
      const due = new Date(Date.now() + 3 * 86400000).toLocaleDateString('ko-KR')
      await tools.draft_rfq_mails.run({ request_key: p.request_key, line_no: p.line_no, vendors: newCodes, due }, { user, s, cards: drafts, emit })
      if (drafts.length !== newCodes.length) throw new Error('일부 업체의 수신 정보를 확인하지 못했어요.')
    }
    if (changingSelection) {
      const removed = previous.filter((code) => !selected.includes(code))
      for (const message of s.messages) {
        for (const mail of message.cards) {
          const target = pending(s)[mail.id]
          if (mail.type !== 'mail' || target?.requestKey !== p?.request_key || target?.lineNo !== p?.line_no || !removed.includes(target?.vendor)) continue
          if (mail.status === 'rejected' || mail.status === 'cancelled') continue
          const approved = mail.status === 'sent' || mail.status === 'approved'
          const next = { ...mail, status: approved ? mail.status : 'cancelled' as const, actions: [],
            previousApproval: approved ? { version: mail.version } : mail.previousApproval,
            done: approved ? mail.done ?? done : { ...done, label: '취소됨' } }
          replaceCard(s, message.id, next)
          emit({ type: 'card', messageId: message.id, card: next })
          recordWork(s, { kind: approved ? 'approval_invalidated' : 'draft_cancelled', label: `${mail.vendor} v${mail.version} ${approved ? '승인 무효' : '초안 취소'}`, cardId: mail.id })
        }
      }
    }
    update({ ...card, rows: card.rows.map((r) => ({ ...r, selected: selected.includes(r.code) })), done })
    // 모델을 거치지 않고 처리했으니 다음 턴이 어느 품목행 얘기인지 알게 주제와 메모를 남김
    s.context.requestKey = p.request_key
    s.context.lineNo = p.line_no
    const names = card.rows.filter((r) => selected.includes(r.code)).map((r) => r.name).join(', ')
    ;((s.context as any).notes ??= []).push(`[화면 조작] 사용자가 ${p.request_key} 품목행 ${p.line_no}에서 ${names || '업체 없음'}을 골랐어요.${drafts.length ? ` 견적요청 메일 초안 ${drafts.length}건을 만들었어요.` : ''}`)
    if (drafts.length) emit({ type: 'message', message: addMessage(s, {
      role: 'assistant', text: '견적요청 메일 초안을 준비했어요. 수신자와 내용을 확인해 주세요.', mascot: 'awaiting-approval', cards: drafts,
    }) })
    return
  }

  if (card.type === 'mail') {
    if (card.status === 'cancelled') throw new Error('취소된 초안이에요.')
    if (action === 'approve' && payload?.version !== card.version) throw new Error('초안이 바뀌었어요. 최신 버전을 다시 확인해 주세요.')
    if (action === 'edit') {
      if (payload?.version !== card.version) throw new Error('초안이 바뀌었어요. 최신 버전을 다시 확인해 주세요.')
      const next = { ...card, to: payload.to ?? card.to, subject: payload.subject ?? card.subject, body: payload.body ?? card.body, version: card.version + 1 }
      const previousApproval = editingSent ? { version: card.version, nextVersion: next.version }
        : card.previousApproval && { ...card.previousApproval, nextVersion: next.version }
      update({ ...next, title: card.title.replace(/v\d+$/, `v${next.version}`), status: 'draft', done: undefined, previousApproval })
      if (editingSent) recordWork(s, { kind: 'approval_invalidated', label: `${card.vendor} v${card.version} 승인 무효 · v${next.version} 재승인 필요`, cardId })
      event(`${user.name} 님이 ${card.vendor} 초안을 고쳐 v${next.version}로 저장했어요. 다시 승인해야 보내져요.`)
      return
    }
    if (action === 'reject') { update({ ...card, status: 'rejected', done }); event(`${card.vendor} 메일은 보내지 않아요.`) }
    if (action === 'approve') {
      update({ ...card, status: 'sent', done: { ...done, label: '승인함' } })
      const o = { id: newId('o'), sessionId: s.id, cardId, vendor: p.vendor, vendorName: card.vendor, kind: card.kind, to: card.to, subject: card.subject, body: card.body, version: card.version, requestKey: p.requestKey, lineNo: p.lineNo, sentAt: now() }
      recordWork(s, { kind: 'approved', label: `${card.vendor} v${card.version} 승인 · ${user.name}`, cardId })
      addOutbox(o)
      recordWork(s, { kind: 'sent', label: `${card.vendor} 메일 발송`, cardId, at: o.sentAt })
      scheduleReply(o)
      event(`${card.vendor}에 ${({ rfq: '견적요청', reminder: '독촉', inquiry: '재문의', negotiation: '협상', extension: '기한 연장' } as Record<string, string>)[card.kind] ?? ''} 메일을 보냈어요 · ${hhmm()}`)
    }
    const openMails = s.messages.find((m) => m.id === msg.id)!.cards.filter((c) => c.type === 'mail' && !c.done)
    if (!openMails.length) return runTurn(user, s, '[화면 조작] 이 카드의 메일 승인·거절을 모두 마쳤어요. 보낸 곳과 회신 기한을 짧게 알리고, 회신이 오면 알려 준다고 해 주세요.', emit)
    return
  }

  if (card.type === 'bundle') {
    if (action === 'reject') { update({ ...card, done }); return runTurn(user, s, '[화면 조작] 사용자가 최종 견적 묶음을 거절했어요. ERP로 보내지 않았어요. 다음에 할 일을 물어봐 주세요.', emit) }
    try {
      const h = await vdf.handoff(user, p)
      update({ ...card, done: { ...done, label: '승인함' } })
      recordWork(s, { kind: 'approved', label: `${card.title} 승인 · ${user.name}`, cardId })
      recordWork(s, { kind: 'handed_off', label: `ERP 전송 · ${h.receipt_no}`, cardId })
      emit({ type: 'message', message: addMessage(s, { role: 'assistant', text: 'VDF ERP에 보냈어요.', mascot: 'completed', cards: [{ id: newId('c'), type: 'result', title: 'ERP 전송 결과', tone: 'ok', rows: [{ label: 'PR', value: h.request_key }, { label: '접수번호', value: h.receipt_no }, { label: '받은 시각', value: new Date(h.received_at.replace(' ', 'T') + 'Z').toLocaleString('ko-KR', { timeZone: 'Asia/Seoul' }) } /* VDF는 UTC로 줌 */, { label: '견적', value: `${p.offers.length}건 · 순위대로` }], note: 'ERP는 견적을 받기만 하고, 발주는 ERP 구매 담당자가 확정해요.', link: { label: 'VDF ERP에서 보기', href: VDF_WEB } }] }) })
      return runTurn(user, s, `[화면 조작] 사용자가 승인해 ERP 전송을 마쳤어요(접수번호 ${h.receipt_no}). 마무리 인사와 남은 일을 제안해 주세요.`, emit)
    } catch (e) {
      if (!(e instanceof ErpError)) throw e
      emit({ type: 'message', message: addMessage(s, { role: 'assistant', text: 'ERP가 받지 않았어요.', mascot: 'error', cards: [{ id: newId('c'), type: 'result', title: 'ERP 전송 결과', tone: 'fail', rows: [{ label: '사유', value: e.message }, { label: '보낸 범위', value: `${p.request_key} · 견적 ${p.offers.length}건` }], note: '승인 카드는 그대로 두었어요. 원인을 고친 뒤 다시 승인할 수 있어요.', link: { label: 'VDF ERP 열기', href: VDF_WEB } }] }) })
      return
    }
  }

  if (card.type === 'human_check') {
    update({ ...card, done })
    return runTurn(user, s, action === 'stop' ? '[화면 조작] 사용자가 여기서 종료를 골랐어요. 지금까지 찾은 것으로 마무리해 주세요.' : '[화면 조작] 사용자가 계속 진행을 골랐어요. 이어서 진행해 주세요.', emit)
  }
  throw new Error('처리할 수 없는 버튼이에요.')
}

// ---------- 업체 회신 시뮬레이션 ----------
// shortcut: 실제 메일 수신 대신 단가표·업체 DB로 견적을 만들어 일정 시간 뒤 도착시킨다. 메일 연동이 생기면 수신 처리로 바꾼다.

function scheduleReply(o: ReturnType<typeof outbox>[number]) {
  if (!['rfq', 'negotiation', 'reminder'].includes(o.kind)) return
  setTimeout(() => reply(o).catch((e) => console.error('[reply]', e)), REPLY_MS)
}

async function reply(o: ReturnType<typeof outbox>[number]) {
  const s = findSession(o.sessionId)
  if (!s || o.replyAt) return
  const prev = quotes().find((q) => q.vendor === o.vendor && q.requestKey === o.requestKey && q.lineNo === o.lineNo)
  if (o.kind === 'reminder' && prev) return
  const pr = await vdf.pr(BUYER, o.requestKey)
  const line = pr.lines.find((l) => l.line_no === o.lineNo)!
  const price = line.item_code ? (await vdf.prices(BUYER, line.item_code)).find((p) => p.supplier === o.vendor) : undefined
  const cand = vendorDb.candidates.find((c: any) => c.name === o.vendor)
  if (!price && !cand?.quote) return // 회신하지 않는 업체
  const base = price?.unit_minor ?? Math.round((await vdf.prices(BUYER, line.item_code ?? '')).reduce((a, p) => Math.min(a, p.unit_minor), Infinity) * cand.quote.unitRate / 100) * 100
  const unit = o.kind === 'negotiation' && prev ? Math.round(prev.unit * 0.98 / 100) * 100 : base
  const days = price?.lead_days ?? cand.quote.leadDays
  const lead = new Date(); lead.setDate(lead.getDate() + days)
  const terms = vendorDb.terms[o.vendor] ?? cand?.quote ?? { pay: '납품 후 30일 현금', moq: 1 }
  const estimated = o.vendor === 'V16' // 발주 후 기간으로만 답하는 업체
  const version = (prev?.version ?? 0) + 1
  const source = estimated
    ? { title: `${o.vendorName} 회신 메일 본문`, lines: [`요청하신 ${line.item_name} ${line.remaining} ${line.uom} 견적 드립니다.`, `단가 ${won(unit)}(VAT 별도), 총 ${won(unit * line.remaining)}입니다.`, `납기는 발주 후 ${days}일 이내 납품 가능합니다.`, `결제는 ${terms.pay} 조건입니다.`, `최소 주문은 ${terms.moq} ${line.uom}부터 가능합니다.`] }
    : { title: `${o.vendorName} 견적서 · 1쪽`, lines: [`품명: ${line.item_name}, ${line.specification}`, `수량 ${line.remaining} ${line.uom} · 단가 ${won(unit)} · 공급가액 ${won(unit * line.remaining)}`, `부가세 ${won(unit * line.remaining * 0.1)} · 배송비 별도`, `납기: ${mmdd(lead.toISOString())} · 결제: ${terms.pay}`, `최소 주문 수량 ${terms.moq} ${line.uom} · 견적 유효기간 30일`] }
  addQuote({ vendor: o.vendor, vendorName: o.vendorName, requestKey: o.requestKey, lineNo: o.lineNo, qty: line.remaining, unit, leadDate: lead.toISOString().slice(0, 10), leadEstimated: estimated, pay: terms.pay, moq: terms.moq, receivedAt: now(), source, version })
  o.replyAt = now()
  save()
  const replied = outbox().filter((x) => x.sessionId === s.id && x.replyAt && x.kind === 'rfq').length
  setNotice(s, 'reply', `회신 ${replied}`)
  const message = s.hold
    ? addMessage(s, { role: 'event', cards: [], text: `${o.vendorName} 회신 도착 (보류 중이라 기록만)` })
    : addMessage(s, { role: 'assistant', mascot: 'idle', cards: [], text: `${o.vendorName}에서 ${o.kind === 'negotiation' ? '조정한 견적' : '견적'}을 보냈어요. 단가 ${won(unit)}, 납기 ${mmdd(lead.toISOString())}${estimated ? '(추정)' : ''}이에요.`, chips: [`${o.requestKey} 견적 비교해 줘`, '회신 현황 알려 줘'] })
  recordWork(s, { kind: 'replied', label: s.hold ? `${o.vendorName} 회신 도착 (보류 중이라 기록만)` : `${o.vendorName} 회신 도착`, messageId: message.id, sourceId: o.id, at: message.at })
  // 진행 중인 턴과 섞이지 않게 다음 사용자 턴 앞에 붙인다
  ;((s.context as any).notes ??= []).push(`[알림] ${o.vendorName} 견적 회신 도착(${o.requestKey} 품목행 ${o.lineNo}, 단가 ${won(unit)}, v${version}${s.hold ? ', 보류 중이라 기록만' : ''}).`)
  save()
}

// 서버가 다시 뜨면 아직 회신 전인 발송 건의 타이머를 다시 건다
export const resumeReplies = () => outbox().filter((o) => !o.replyAt).forEach(scheduleReply)
