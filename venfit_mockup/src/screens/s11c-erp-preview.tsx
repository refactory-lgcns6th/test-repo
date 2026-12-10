import { ChatScreen } from '../components/ChatScreen'
import { Btn, BotMsg, Card, KV } from '../components/ui'
import { buyerPast, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'erp-preview', code: '11-C', title: 'ERP 인계 데이터 미리보기', group: '예외·분기', figma: '230:1183', order: 113 }

const { uni } = quotes

export default function ErpPreview() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} · ERP 전송 미리보기`}
      chips={[{ label: '최종 승인 화면 열기', href: to('final-erp') }, { label: '공급사 다시 선택', href: to('final-vendor') }]}
    >
      <BotMsg lead="전송 대상과 현재 견적 버전을 확인해 주세요.">
        <Card title="ERP 인계 예정 데이터">
          <p className="t-meta c-secondary" style={{ margin: 0 }}>선택한 업체의 현재 견적 정보를 승인 화면에서 다시 확인할 수 있어요.</p>
          <KV rows={[
            ['구매요청·품목행', `${pr.id} · ${pr.line} · ${pr.matCode}`],
            ['전송 대상', `${uni.name}(${uni.code}) · 최신 확인 견적`],
            ['수량·금액·납기', `${pr.qty} · ${uni.goods}(세전) · ${uni.lead} ${uni.leadNote}`],
            ['승인 조건', '승인한 견적 버전만 인계해요. 변경 시 다시 승인해 주세요.'],
          ]} />
        </Card>
        <div className="card-actions">
          <Btn kind="primary" href={to('final-erp')}>최종 승인 화면 열기</Btn>
          <Btn href={to('final-vendor')}>공급사 다시 선택</Btn>
        </div>
      </BotMsg>
    </ChatScreen>
  )
}
