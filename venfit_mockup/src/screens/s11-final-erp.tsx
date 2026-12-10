import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Card, DoneActions, KV, NextStep, UserMsg } from '../components/ui'
import { buyerPast, erpReceipt, people, pr, quotes, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'final-erp', code: '11', title: '최종 견적 승인과 ERP 접수', group: '구매 담당자', figma: '136:17738', order: 110 }

const { uni, grip } = quotes

export default function FinalErp() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 견적 비교`, current: true, prLinked: true }], past: [{ title: `${pr.id} 업체 추천`, href: to('vendors') }, ...buyerPast], newChatHref: to('briefing') }}
      title={`${pr.id} 견적 비교`}
      headerRight="12월 9일"
      chips={[{ label: '남은 일 브리핑', href: to('briefing') }, 'PR-1038 승인 대기 보기', { label: '전송 내역 보기', href: to('work-history') }]}
      predictions={['남은 일 브리핑해 줘', 'PR-1038 승인 대기 보여 줘', '전송 내역 보여 줘']}
      initialTyped="남은 "
    >
      <UserMsg>{uni.name}으로 ERP 전송 준비해 줘</UserMsg>
      <BotMsg lead="ERP로 보낼 최종 견적 묶음이에요. 승인하면 VDF ERP에 견적 정보를 보내요." time="09:42">
        <Card title={`최종 견적 묶음 v1 · ${pr.id}`} meta="비교표 v1 기준">
          <KV rows={[
            [pr.line, `${pr.item} ${pr.qty}`],
            ['업체', `${uni.name} (${uni.code}) · 12월 8일 회신본`],
            ['금액', `단가 ${uni.unit} · 물품 금액 ${uni.goods}`],
            ['납기', `${uni.lead} ${uni.leadNote}`],
            ['추천 사유', `물품 금액이 ${grip.name}보다 60,000원 낮고(${uni.goods} 대 ${grip.goods}), 확정 납기 ${uni.lead}이 희망 입고일 ${pr.dueShort}보다 6일 빨라요.`, '금액·날짜는 비교표 값과 맞춰 봤어요'],
            ['제외 범위', `${grip.name} 견적은 비교만 하고 보내지 않아요. 미회신·미확인 업체는 없어요.`],
          ]} />
          <DoneActions done="승인함" rest={['거절']} by={`${people.buyer.name} · 12월 9일 09:43`} />
        </Card>
      </BotMsg>
      <BotMsg lead="VDF ERP에 보냈어요. 업체별 수신 결과예요." mascot="completed" time="09:44">
        <Card title="ERP 전송 결과">
          <div className="tbl-wrap">
            <table className="tbl num">
              <thead><tr><th>업체</th><th>품목행</th><th>ERP 결과</th><th>접수번호</th><th>시각</th></tr></thead>
              <tbody>
                <tr>
                  <td className="t-body-strong" style={{ fontSize: 13 }}>{uni.name}</td>
                  <td>10</td>
                  <td>✓ 수신</td>
                  <td>{erpReceipt}</td>
                  <td>09:44</td>
                </tr>
              </tbody>
            </table>
          </div>
          <span className="t-caption">승인한 범위를 ERP가 모두 받았어요. 인계 완료. 요청자 {people.requester.name} 님께도 알렸어요.</span>
        </Card>
        <NextStep
          question={`${pr.id}은 여기서 마무리됐어요. 남은 일을 볼까요?`}
          actions={[{ label: '남은 일 브리핑', href: to('briefing') }, { label: '전송 내역 보기', href: to('work-history') }]}
        />
      </BotMsg>
    </ChatScreen>
  )
}
