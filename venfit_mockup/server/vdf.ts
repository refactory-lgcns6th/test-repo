// VDF디스플레이 mock ERP의 Ven:Fit 외부 API 어댑터 (mock_companies/docs/venfit-integration.md)
import type { User } from '../shared/contract.ts'

const BASE = process.env.VDF_API_BASE ?? 'http://127.0.0.1:8101/api'
const KEY = process.env.VDF_API_KEY ?? 'vdf-demo-key'
export const VDF_WEB = process.env.VDF_WEB_URL ?? 'http://127.0.0.1:8100'

export class ErpError extends Error {
  status: number
  body: unknown
  constructor(status: number, message: string, body?: unknown) {
    super(message)
    this.status = status
    this.body = body
  }
}

async function call<T>(user: User, method: string, path: string, body?: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch(BASE + path, {
      method,
      headers: { 'X-Api-Key': KEY, 'X-Erp-User': user.erpUser, ...(body ? { 'Content-Type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(8000),
    })
  } catch {
    throw new ErpError(0, 'VDF ERP에 연결하지 못했어요.')
  }
  const data = (await res.json().catch(() => ({}))) as { error?: { message?: string } }
  if (!res.ok) throw new ErpError(res.status, data.error?.message ?? `ERP 오류 ${res.status}`, data)
  return data as T
}

export type ErpItem = { code: string; name: string; specification: string; uom_code: string; uom_label: string; pack_uom_code: string | null; pack_qty_milli: number | null }
export type ErpLine = { line_no: number; item_code: string | null; item_name: string; specification: string; uom: string; requested: number; remaining: number; need_by: string | null; equipment: string; note: string }
export type ErpPr = {
  request_key: string; requested_by: string; requested_on: string; need_by: string; reason: string; title: string
  status: { code: string; label: string }; lines: ErpLine[]
}
export type ErpPrice = { supplier: string; supplier_name: string; item_code: string; unit_minor: number; minimum_qty_milli: number; lead_days: number }
export type ErpHistory = { supplier?: string; supplier_name?: string; awarded_at?: string; qty?: number; unit_minor?: number; delivery_on?: string }
export type ErpSupplier = { code: string; name: string; active: number; contacts: { code: string; name: string; email: string }[] }
export type ErpHandoff = { receipt_no: string; request_key: string; received_at: string; replay: boolean }

export const vdf = {
  ping: async (user: User) => { await call(user, 'GET', '/master/me'); return true },
  items: (user: User, q: string) => call<ErpItem[]>(user, 'GET', `/master/items?q=${encodeURIComponent(q)}`),
  prs: (user: User) => call<ErpPr[]>(user, 'GET', '/purchase/purchase-requests'),
  pr: (user: User, key: string) => call<ErpPr>(user, 'GET', `/purchase/purchase-requests/${encodeURIComponent(key)}`),
  prices: (user: User, item: string) => call<ErpPrice[]>(user, 'GET', `/master/prices?item=${encodeURIComponent(item)}`),
  history: (user: User, item: string) => call<ErpHistory[]>(user, 'GET', `/purchase/purchase-history?item=${encodeURIComponent(item)}`),
  suppliers: (user: User) => call<ErpSupplier[]>(user, 'GET', '/master/suppliers'),
  createPr: (user: User, body: unknown) => call<ErpPr>(user, 'POST', '/purchase/purchase-requests', body),
  handoff: (user: User, body: unknown) => call<ErpHandoff>(user, 'POST', '/purchase/quote-handoffs', body),
}
