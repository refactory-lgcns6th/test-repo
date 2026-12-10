import { useState } from 'react'
import { Composer } from '../components/Composer'
import { UserMsg } from '../components/ui'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'composer-states', code: '공통 입력창', title: '입력창 자동완성과 추천 칩', group: '공통', figma: '136:17887', order: 15 }

const states: [string, string, string[], string][] = [
  ['1 · 입력 전', '', ['PR-1043 업체 추천 보여 줘'], '빈 입력창에는 다음 할 일 한 문장을 통째로 보여 줘요. 플레이스홀더 자리를 대신해요.'],
  ['2 · 입력 중', '유니진공으로 ', ['유니진공으로 ERP 전송 준비해 줘'], '친 글자 뒤에 이어질 말만 회색으로 붙여요. 다른 글자를 치면 다시 예측하고, Esc로 숨겨요.'],
  ['3 · Tab 누른 뒤', '유니진공으로 ERP 전송 준비해 줘', [], '회색 글자가 입력한 글자가 돼요. 보내기는 Enter나 버튼으로 따로 해요. 고스트가 없을 때 Tab은 원래대로 다음 칸으로 가요.'],
]

const chips = ['최종 견적 ERP 전송 준비', '진공그립텍에 협상 초안', '진공그립텍에 납기 재문의']
const predictions = ['PR-1043 업체 추천 보여 줘', 'PR-1043 견적 비교 보여 줘', '최종 견적 ERP 전송 준비해 줘', '진공그립텍에 협상 초안 만들어 줘', '진공그립텍에 납기 재문의해 줘']

export default function ComposerStates() {
  const [sent, setSent] = useState<string[]>([])
  return (
    <main style={{ maxWidth: 1040, margin: '0 auto', padding: '56px 32px 80px', display: 'flex', flexDirection: 'column', gap: 40 }}>
      <header style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <h1 className="t-greeting" style={{ margin: 0 }}>입력창 자동완성과 추천 칩</h1>
        <p className="t-body c-secondary" style={{ margin: 0 }}>벤핏은 지금 대화 단계에서 다음에 할 말을 예측해 회색으로 먼저 보여 줘요. Tab을 눌러야 입력되고, 받기 전에는 아무것도 실행하지 않아요.</p>
      </header>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: 24 }}>
        {states.map(([label, typed, preds, desc]) => (
          <section key={label} style={{ display: 'flex', flexDirection: 'column', gap: 12 }} aria-label={label}>
            <Composer predictions={preds} initialTyped={typed} attach={false} />
            <h2 className="t-body-strong" style={{ margin: 0 }}>{label}</h2>
            <p className="t-meta c-secondary" style={{ margin: 0 }}>{desc}</p>
          </section>
        ))}
      </div>

      <section style={{ display: 'flex', flexDirection: 'column', gap: 12, paddingTop: 32, borderTop: '1px solid var(--color-border)' }} aria-labelledby="try-title">
        <h2 id="try-title" className="t-body-strong" style={{ margin: 0 }}>직접 해 보기</h2>
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'flex-end', gap: 24 }}>
          <div style={{ flex: '1 1 460px', maxWidth: 460, display: 'flex', flexDirection: 'column', gap: 12 }}>
            {sent.map((t, i) => <UserMsg key={i}>{t}</UserMsg>)}
            <h3 className="t-body-strong" style={{ margin: 0 }}>추천 칩</h3>
            <div className="chips" aria-label="추천 대화">
              {chips.map((c) => <button key={c} type="button" className="chip" onClick={() => setSent([...sent, c])}>{c}</button>)}
            </div>
            <Composer predictions={predictions} initialTyped="PR-1043 " onSend={(t) => setSent([...sent, t])} attach={false} />
          </div>
          <p className="t-meta c-secondary" style={{ flex: '1 1 280px', margin: '0 0 48px' }}>응답 끝 '다음에 할 일' 버튼과 같은 문장을 입력창 위에도 둬요. 첫 칩이 추천이고, 누르면 그 문장을 바로 보내요. 칩은 최대 3개예요.</p>
        </div>
        <p className="t-caption" style={{ margin: 0 }}>Play에서 입력창을 누르고 'PR-1043 견'까지 쳐 보거나 지운 뒤 Tab을 눌러 보세요.</p>
      </section>
    </main>
  )
}
