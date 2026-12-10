import type { SessionSummary, TraceStep } from '../../shared/contract'

const Check = () => (
  <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path className="draw" d="M2.5 6.2 5 8.6 9.6 3.6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
)

// 답을 만드는 동안: 에이전트가 지금 하는 일을 한 줄씩 쌓아 보여 줌(끝난 단계는 체크, 지금 단계는 빛이 흐름)
export function WorkLive({ steps }: { steps: string[] }) {
  const list = steps.length ? steps : ['요청을 읽는 중']
  return (
    <article className="msg-bot work-live" aria-label="벤핏 작업 과정">
      <div className="msg-bot-lead is-thinking">
        <img src="/brand/mascot/venfit-mascot-a-thinking.svg" alt="" />
        <p className="t-body">벤핏이 일하는 중…</p>
      </div>
      <ol className="work-steps">
        {list.map((s, i) => {
          const active = i === list.length - 1
          return (
            <li key={i} className={active ? 'is-active' : 'is-done'}>
              <span className="work-mark">{active ? <span className="work-spin" /> : <Check />}</span>
              <span className="work-text">{active ? s : s.replace(/ 중( ·|$)/, '$1')}</span>
            </li>
          )
        })}
      </ol>
    </article>
  )
}

// 답이 끝난 뒤: 'n단계 · 몇 초' 한 줄로 접어 두고, 누르면 펼쳐 봄
export function TraceSummary({ trace, took }: { trace: TraceStep[]; took?: number }) {
  return (
    <details className="work-sum">
      <summary>작업 {trace.length}단계{took ? ` · ${(took / 1000).toFixed(1)}초` : ''}</summary>
      <ol className="work-steps">
        {trace.map((s, i) => (
          <li key={i} className="is-done">
            <span className="work-mark"><Check /></span>
            <span className="work-text">{s.text}</span>
            <span className="work-ms num">{(s.ms / 1000).toFixed(1)}초</span>
          </li>
        ))}
      </ol>
    </details>
  )
}

// 대화 위 구매 진행 단계 표시줄
export function StageBar({ stage }: { stage: NonNullable<SessionSummary['stage']> }) {
  return (
    <ol className="stage" aria-label="구매 진행 단계">
      {stage.steps.map((s, i) => {
        const done = i <= stage.at
        const next = i === stage.at + 1
        return (
          <li key={s} className={done ? 'is-done' : next ? 'is-next' : undefined} aria-current={next ? 'step' : undefined}>
            <span className="stage-dot">{done ? <Check /> : i + 1}</span>
            <span className="stage-label">{s}</span>
            <span className="sr-only">{done ? '끝남' : next ? '다음 단계' : '남음'}</span>
          </li>
        )
      })}
    </ol>
  )
}

// 업체 회신 도착 같은 알림: 오른쪽 위에 유리 카드로 미끄러져 들어오고, 누르면 그 대화로 감
export type Toast = { id: string; title: string; text: string; href: string }
export function Toasts({ items, onClose }: { items: Toast[]; onClose: (id: string) => void }) {
  return (
    <div className="toasts" role="status" aria-live="polite">
      {items.map((t) => (
        <a key={t.id} className="toast" href={t.href} onClick={() => onClose(t.id)}>
          <img src="/brand/mascot/venfit-mascot-a-completed.svg" alt="" width={32} height={32} />
          <span><b>{t.title}</b><span>{t.text}</span></span>
        </a>
      ))}
    </div>
  )
}

// 견적 비교표 위 막대: 단가를 최저가 대비로 보여 주고 최저가 막대만 남색으로 채움
export function QuoteBars({ rows }: { rows: { cells: string[] }[] }) {
  const won = (s = '') => Number(s.replace(/[^\d]/g, '')) || 0
  const data = rows.map((r) => ({ name: r.cells[0], price: won(r.cells[1]) })).filter((d) => d.price)
  if (data.length < 2) return null
  const min = Math.min(...data.map((d) => d.price))
  const max = Math.max(...data.map((d) => d.price))
  return (
    <div className="qbars" aria-hidden="true">
      {data.map((d, i) => (
        <div key={d.name} className={`qbar${d.price === min ? ' is-best' : ''}`}>
          <span className="qbar-name">{d.name}</span>
          <span className="qbar-track">
            {/* 차이가 작아도 보이게 최저가를 55%, 최고가를 100%로 둠. 실제 차액은 오른쪽 글자로 */}
            <span className="qbar-fill" style={{ width: `${55 + (45 * (d.price - min)) / (max - min || 1)}%`, animationDelay: `${i * 120}ms` }} />
          </span>
          <span className="qbar-val num">{d.price.toLocaleString('ko-KR')}원 · {d.price > min ? `+${(d.price - min).toLocaleString('ko-KR')}원` : '최저'}</span>
        </div>
      ))}
    </div>
  )
}

// ERP 전송 성공: 원이 그려지고 체크가 그어진 뒤 빛이 한 번 퍼짐
export function SuccessMark() {
  return (
    <span className="success-mark" aria-hidden="true">
      <svg width="44" height="44" viewBox="0 0 44 44">
        <circle className="sm-ring" cx="22" cy="22" r="19" fill="none" stroke="currentColor" strokeWidth="2.5" />
        <path className="sm-check" d="M13.5 22.5 19.5 28.5 31 16" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </span>
  )
}
