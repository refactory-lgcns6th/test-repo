import { to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'login', code: '01', title: '공통 로그인', group: '공통', figma: '136:18266', order: 10 }

export default function Login() {
  return (
    <main style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: 24 }}>
      <section className="card" style={{ width: '100%', maxWidth: 388, padding: '28px 32px 40px', gap: 40, background: 'var(--color-glass-surface)', boxShadow: 'var(--shadow-panel)' }}>
        <img src="/brand/venfit-web-120x32.svg" width={120} height={32} alt="Ven:Fit" />
        <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
          <div>
            <h1 className="t-body-strong" style={{ margin: 0 }}>채팅으로 시작하는 구매 자동화</h1>
            <p className="t-body" style={{ margin: 0 }}>구매요청 등록부터 업체 추천, 견적 비교까지 벤핏이 대화 속에서 도와드려요.</p>
          </div>
          <a className="btn btn-primary" href={to('new-request')} style={{ width: '100%' }}>회사 계정으로 로그인</a>
          <p className="t-caption" style={{ margin: 0 }}>
            구매 담당자로 보기: <a href={to('briefing')}>첫 화면 브리핑</a>
          </p>
        </div>
      </section>
    </main>
  )
}
