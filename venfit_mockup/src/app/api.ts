import type { Home, Session, SessionSummary, StreamEvent, User } from '../../shared/contract'

const KEY = 'venfit.user'
export const getUserId = () => localStorage.getItem(KEY)
export const setUserId = (id: string) => localStorage.setItem(KEY, id)
export const logout = () => { localStorage.removeItem(KEY); location.hash = '#/login' }

async function call(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<Response> {
  const id = getUserId()
  const headers: Record<string, string> = {}
  if (id) headers['X-Venfit-User'] = id
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  let res: Response
  try {
    res = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), signal })
  } catch (e) {
    if (signal?.aborted) throw e
    throw new Error('서버에 연결하지 못했어요. 벤핏 서버가 켜져 있는지 확인해 주세요.')
  }
  if (!res.ok) {
    const text = await res.text().catch(() => '')
    let msg = ''
    try { msg = JSON.parse(text).error } catch { msg = text }
    throw new Error(msg || `서버 오류가 났어요. (HTTP ${res.status})`)
  }
  return res
}

const json = <T>(method: string, path: string, body?: unknown) => call(method, path, body).then((r) => r.json() as Promise<T>)

// 줄마다 StreamEvent 하나(NDJSON)를 읽어 on으로 넘김. 끝까지 읽으면 resolve
export async function readStream(res: Response, on: (e: StreamEvent) => void) {
  if (!res.body) throw new Error('응답 스트림이 비어 있어요.')
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += value
    const lines = buf.split('\n')
    buf = lines.pop() ?? ''
    for (const line of lines) if (line.trim()) on(JSON.parse(line) as StreamEvent)
  }
  if (buf.trim()) on(JSON.parse(buf) as StreamEvent)
}

const s = (id: string) => `/api/sessions/${encodeURIComponent(id)}`

export const api = {
  users: () => json<User[]>('GET', '/api/users'),
  home: () => json<Home>('GET', '/api/home'),
  sessions: () => json<SessionSummary[]>('GET', '/api/sessions'),
  createSession: () => json<Session>('POST', '/api/sessions'),
  session: (id: string) => json<Session>('GET', s(id)),
  read: (id: string) => call('POST', `${s(id)}/read`).then(() => undefined),
  hold: (id: string, held: boolean, reason?: string) => json<SessionSummary>('POST', `${s(id)}/hold`, { held, reason }),
  archive: (id: string, archived: boolean) => json<SessionSummary>('POST', `${s(id)}/archive`, { archived }),
  send: (id: string, text: string, on: (e: StreamEvent) => void, signal?: AbortSignal) => call('POST', `${s(id)}/messages`, { text }, signal).then((r) => readStream(r, on)),
  act: (id: string, body: { cardId: string; action: string; payload?: unknown }, on: (e: StreamEvent) => void, signal?: AbortSignal) =>
    call('POST', `${s(id)}/act`, body, signal).then((r) => readStream(r, on)),
}

const pad = (n: number) => String(n).padStart(2, '0')
export const hhmm = (iso: string) => { const d = new Date(iso); return isNaN(+d) ? iso : `${pad(d.getHours())}:${pad(d.getMinutes())}` }
export const stamp = (iso: string) => { const d = new Date(iso); return isNaN(+d) ? iso : `${d.getMonth() + 1}월 ${d.getDate()}일 ${hhmm(iso)}` }
export const isToday = (iso: string) => new Date(iso).toDateString() === new Date().toDateString()
