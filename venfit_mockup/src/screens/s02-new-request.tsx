import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Card, NextStep, UserMsg } from '../components/ui'
import { pr, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'new-request', code: '02', title: '새 구매요청 대화', group: '요청자', figma: '136:17178', order: 20 }

const rows: [string, string, string | null, 'ok' | 'unknown'][] = [
  ['품목', pr.item, null, 'ok'],
  ['수량', pr.qty, null, 'ok'],
  ['용도', 'TFE 증착기 A 교체', null, 'ok'],
  ['규격', '확인이 필요해요', `최근 요청: ${pr.model}, 알루미나 세라믹 Ø6×120mm`, 'unknown'],
  ['희망 입고일', '확인이 필요해요', null, 'unknown'],
]

export default function NewRequest() {
  return (
    <ChatScreen
      sidebar={{ persona: 'requester', today: [{ title: '글라스 리프트 핀 요청', current: true }], past: [{ title: 'PR-1029 정전척 세정 요청' }] }}
      title="글라스 리프트 핀 요청"
      chips={[{ label: '같은 규격, 12월 24일까지 필요해요', href: to('erp-confirm') }, '규격을 직접 적을게요', '요청 취소']}
      predictions={['네, 같은 규격이고 12월 24일까지 필요해요', '규격을 직접 적을게요', '요청 취소할게요']}
      initialTyped="네, 같은 규격이고"
      note="등록 버튼을 누르기 전에는 ERP에 아무것도 올라가지 않아요."
    >
      <UserMsg>TFE 증착기 A 리프트 핀 교체하려고요. 글라스 리프트 핀 20개 필요해요.</UserMsg>
      <BotMsg lead="글라스 리프트 핀 20 EA로 요청 초안을 만들었어요. 규격과 희망 입고일만 알려 주시면 ERP 품목을 찾아 볼게요." time="09:06">
        <Card title="요청 정보" meta="초안 v1">
          <dl className="kv" style={{ gridTemplateColumns: '112px 1fr auto' }}>
            {rows.map(([k, v, note, st]) => (
              <div key={k} style={{ display: 'contents' }}>
                <dt>{k}</dt>
                <dd>{v}{note && <span className="t-caption">{note}</span>}</dd>
                <dd className="t-meta" style={{ fontWeight: st === 'unknown' ? 600 : 500 }}>{st === 'ok' ? '✓ 확인' : '? 미확인'}</dd>
              </div>
            ))}
          </dl>
        </Card>
        <NextStep
          question={`최근 요청과 같은 규격(${pr.model})인가요?`}
          actions={[{ label: '네, 같은 규격이에요', href: to('erp-confirm'), kind: 'choice' }, { label: '다른 규격이에요', kind: 'choice' }]}
        />
      </BotMsg>
    </ChatScreen>
  )
}
