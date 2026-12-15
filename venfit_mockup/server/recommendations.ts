import type { Card } from '../shared/contract.ts'
import { BUYER } from './accounts.ts'
import { tools } from './agent.ts'
import { addMessage, createSession, save, sessionsOf, type StoredSession } from './store.ts'
import { vdf } from './vdf.ts'

const running = new Set<string>()

export function queueRecommendation(prKey: string, title = '') {
  const existing = sessionsOf(BUYER.id).find((session) => session.prKey === prKey && session.recommendation)
  if (existing) return existing
  const session = createSession(BUYER.id, [prKey, title].filter(Boolean).join(' '))
  session.prKey = prKey
  session.context.requestKey = prKey
  session.recommendation = { status: 'pending' }
  save()
  void recommend(session)
  return session
}

export function resumeRecommendations() {
  for (const session of sessionsOf(BUYER.id)) {
    if (session.recommendation?.status === 'pending' && session.prKey) void recommend(session)
  }
}

async function recommend(session: StoredSession) {
  const key = session.prKey!
  if (running.has(key)) return
  running.add(key)
  try {
    const pr = await vdf.pr(BUYER, key)
    const lines = pr.lines.filter((line) => line.remaining > 0)
    const cards: Card[] = []
    for (const line of lines) {
      await tools.recommend_vendors.run({ request_key: key, line_no: line.line_no }, { user: BUYER, s: session, cards, emit: () => {} })
    }
    if (cards.length !== lines.length || !cards.length) throw new Error('일부 품목의 업체 후보를 준비하지 못했어요.')
    const count = new Set(cards.flatMap((card) => card.type === 'vendors' ? card.rows.map((row) => row.code) : [])).size
    if (!count) throw new Error('추천할 업체 후보를 확인하지 못했어요.')
    session.recommendation = { status: 'ready', count }
    addMessage(session, { role: 'assistant', text: `${key} 업체 추천을 준비했어요.`, mascot: 'completed', cards })
  } catch (error) {
    session.recommendation = { status: 'failed' }
    addMessage(session, { role: 'assistant', text: `업체 추천 확인 필요 · ${error instanceof Error ? error.message : '추천 결과를 확인하지 못했어요.'}`, mascot: 'needs-review', cards: [] })
  } finally {
    running.delete(key)
  }
}
