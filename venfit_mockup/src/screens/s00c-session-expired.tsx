import { ChatScreen } from '../components/ChatScreen'
import { BotMsg, Card, KV, NextStep, UserMsg } from '../components/ui'
import { buyerPast, pr, quotes, rfq, to } from '../data/demo'
import type { ScreenMeta } from './types'

export const meta: ScreenMeta = { slug: 'session-expired', code: '00-C', title: '세션 만료 후 다시 로그인', group: '공통', figma: '', order: 16, added: 'SYS-02-E1 · ST-01·02' }

// 08 메일 승인을 기다리던 중 만료된 경우. 다시 로그인하면 08로 돌아감
export default function SessionExpired() {
  return (
    <ChatScreen
      sidebar={{ persona: 'buyer', today: [{ title: `${pr.id} 업체 추천`, current: true, prLinked: true, notice: 'wait' }], past: buyerPast, newChatHref: to('briefing') }}
      title={`${pr.id} 업체 추천`}
      headerRight={rfq.id}
      composerDisabled
      attach={false}
      note="다시 로그인하면 입력할 수 있어요."
    >
      <UserMsg>선택한 2곳에 견적 요청해 줘</UserMsg>
      <BotMsg lead={`업체별로 메일 초안을 만들었어요. 각각 승인해야 보내져요.`} mascot="awaiting-approval" time="10:18">
        <Card title="승인 기다리는 초안 2건" meta="12월 7일 10:18">
          <KV rows={[
            [quotes.uni.name, '메일 초안 v1 · 승인 전'],
            [quotes.grip.name, '메일 초안 v2 · 승인 전'],
          ]} />
        </Card>
      </BotMsg>
      <BotMsg lead="로그인이 만료되었어요. 다시 로그인하면 이어서 진행해요." mascot="error" time="11:20">
        <Card title="보존한 작업" meta="12월 7일 11:20 만료">
          <KV rows={[
            ['멈춘 단계', '견적요청 메일 승인 대기'],
            ['초안', `${quotes.uni.name} v1 · ${quotes.grip.name} v2 그대로 보존`],
            ['외부 실행', '멈춤 · 보낸 메일 없음'],
            ['다시 로그인 뒤', '권한과 승인 대상 버전을 다시 확인하고 같은 단계로 돌아가요'],
          ]} />
        </Card>
        <NextStep actions={[{ label: '다시 로그인', href: to('rfq-mail-approval') }]} />
      </BotMsg>
    </ChatScreen>
  )
}
