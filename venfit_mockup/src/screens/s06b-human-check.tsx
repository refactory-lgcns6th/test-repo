import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV } from '../components/ui'
import { buyerPast, pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'human-check', code: '06-B', title: '업체 근거에 사람 확인 필요', group: '예외·분기', figma: '136:17825', order: 62 }

const options: [string, string][] = [
  ['여기서 종료', "동진정밀소재를 '미확인'으로 두고 추천을 마쳐요."],
  ['계속 진행', '상한 12회를 한 번 더 써서 공개 자료를 더 찾아요.'],
]

export default function HumanCheck() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 업체 추천`, current: true, prLinked: true, notice: 'check' }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 업체 추천`}
      headerRight="12월 7일"
      chips={[{ label: '여기서 종료하고 추천 보기', href: to('vendors') }, '계속 진행', '멈춘 이유 자세히']}
      predictions={['여기서 종료하고 추천 보여 줘', '계속 진행해 줘', '멈춘 이유 자세히 알려 줘']}
      initialTyped="여기서 "
    >
      <BotMsg lead="동진정밀소재 근거를 찾다가 멈췄어요. 계속할지 정해 주세요." mascot="needs-review" time="09:58">
        <Card title="사람 확인이 필요해요">
          <KV rows={[
            ['멈춘 단계', '업체 추천 · 동진정밀소재 근거 수집'],
            ['멈춘 이유', <span className="c-danger">도구 호출이 상한 12회에 닿았어요</span>, '같은 검색어가 3번 반복돼서 더 찾아도 나올 가능성이 낮아요'],
            ['찾은 것', '카탈로그 1건. 길이 80–100mm만 확인, 120mm 근거는 없어요'],
            ['나머지', '다른 업체 판정은 끝났어요. 충족 업체 5곳이에요.'],
          ]} />
          <dl className="kv" style={{ paddingTop: 16, borderTop: '1px solid var(--color-border)', rowGap: 8 }}>
            {options.map(([k, v]) => (
              <div key={k} style={{ display: 'contents' }}>
                <dt style={{ color: 'var(--color-text)', fontWeight: 600 }}>{k}</dt>
                <dd className="t-meta c-secondary">{v}</dd>
              </div>
            ))}
          </dl>
          <div className="card-actions">
            <Btn kind="primary" href={to('vendors')}>여기서 종료</Btn>
            <Btn>계속 진행</Btn>
          </div>
        </Card>
        <div className="next-step"><p>충족 업체가 이미 5곳이라 종료를 권해요.</p></div>
      </BotMsg>
    </ChatScreen>
  )
}
