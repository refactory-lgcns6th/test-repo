import type { SessionSummary, TraceStep } from '../../shared/contract'
import { IconCheck, IconChevronRight } from '../components/Icons'

const past = (s: string) => s.replace(/ 중( ·|$)/, '$1')

// 답을 만드는 동안: 지금 하는 일은 빛이 지나가는 한 줄, 그 아래로 끝난 단계가 쌓임
export function WorkLive({ steps }: { steps: string[] }) {
  const list = steps.length ? steps : ['요청을 읽는 중']
  const now = list[list.length - 1]
  return (
    <div className="msg-ai working enter" aria-label="벤핏 작업 과정">
      <span className="ai-mark" aria-hidden="true" />
      <div className="ai-body">
        <div className="work live-head" role="status" aria-live="polite"><span className="shimmer">{now}</span></div>
        <ol className="steps">
          {list.map((s, i) => {
            const active = i === list.length - 1
            return (
              <li key={i} className={`step ${active ? 'now' : 'done'}`}>
                <span className="ic">{!active && <IconCheck />}</span>
                <span className="x">{active ? s : past(s)}</span>
                <span className="t" />
              </li>
            )
          })}
        </ol>
      </div>
    </div>
  )
}

// 답이 끝난 뒤: '작업 n단계 · 몇 초' 한 줄로 접어 두고, 누르면 단계를 펼쳐 봄
export function TraceSummary({ trace, took }: { trace: TraceStep[]; took?: number }) {
  return (
    <details className="work">
      <summary><span className="chev"><IconChevronRight /></span>작업 {trace.length}단계{took ? ` · ${(took / 1000).toFixed(1)}초` : ''}</summary>
      <ol className="steps">
        {trace.map((s, i) => (
          <li key={i} className="step done">
            <span className="ic"><IconCheck /></span>
            <span className="x">{s.text}</span>
            <span className="t">{(s.ms / 1000).toFixed(1)}초</span>
          </li>
        ))}
      </ol>
    </details>
  )
}

// 머리줄 안 구매 진행 단계: 끝난 단계는 채운 점, 지금 단계는 이름이 진하고 일하는 중이면 빛이 맥박 침
export function StageBar({ stage, live }: { stage: NonNullable<SessionSummary['stage']>; live: boolean }) {
  return (
    <ol className="stages" aria-label="구매 진행 단계">
      {stage.steps.map((s, i) => {
        const done = i <= stage.at
        const now = i === stage.at + 1
        return (
          <li key={s} className={`stage${done ? ' done' : now ? ` now${live ? ' live' : ''}` : ''}`} aria-current={now ? 'step' : undefined}>
            <i /><span>{s}</span>
            <span className="sr">{done ? '끝남' : now ? '지금 단계' : '남음'}</span>
          </li>
        )
      })}
    </ol>
  )
}

// 업체 회신 도착 같은 알림: 오른쪽 위에서 미끄러져 들어오고, 누르면 그 대화로 감
export type Toast = { id: string; title: string; text: string; href: string }
export function Toasts({ items, onClose }: { items: Toast[]; onClose: (id: string) => void }) {
  return (
    <div className="toasts" role="status" aria-live="polite">
      {items.map((t) => (
        <a key={t.id} className="toast" href={t.href} onClick={() => onClose(t.id)}>
          <span className="ai-mark" aria-hidden="true" />
          <span><b>{t.title}</b>{t.text}</span>
        </a>
      ))}
    </div>
  )
}

// 견적 비교표 위 단가 줄: 최저가 대비 길이, 최저가만 강조색
export function QuoteBars({ rows }: { rows: { cells: string[] }[] }) {
  const won = (s = '') => Number(s.replace(/[^\d]/g, '')) || 0
  const data = rows.map((r) => ({ name: r.cells[0], price: won(r.cells[1]) })).filter((d) => d.price)
  if (data.length < 2) return null
  const min = Math.min(...data.map((d) => d.price))
  const max = Math.max(...data.map((d) => d.price))
  return (
    <div className="card-body">
      <div className="lanes" aria-hidden="true">
        {data.map((d, i) => {
          // 차이가 작아도 보이게 최저가를 40%, 최고가를 60%로 두고 끝 글자 자리를 남김. 실제 차액은 끝 글자로
          const w = 40 + (20 * (d.price - min)) / (max - min || 1)
          return (
            <div key={d.name} className="lane">
              <span className="lane-name">{d.name}</span>
              <div className="lane-track">
                <i className={`lane-bar${d.price === min ? ' best' : ''}`} style={{ width: `${w}%`, animationDelay: `${i * 120}ms` }} />
                <span className="lane-end" style={{ left: `${w}%` }}>{d.price.toLocaleString('ko-KR')}원{d.price > min ? ` · +${(d.price - min).toLocaleString('ko-KR')}원` : ' · 최저'}</span>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

// ERP 전송 성공: 원이 그려지고 체크가 그어짐
export function SuccessMark() {
  return (
    <span className="success-mark" aria-hidden="true">
      <svg width="36" height="36" viewBox="0 0 44 44">
        <circle className="sm-ring" cx="22" cy="22" r="19" fill="none" stroke="currentColor" strokeWidth="2.5" />
        <path className="sm-check" d="M13.5 22.5 19.5 28.5 31 16" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </span>
  )
}
