import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from 'react'
import type { Card } from '../../shared/contract'
import { CardView, panelFor, type PanelRef } from './cards'
import { MASCOT } from './intro-svg'
import { applyMode, MODES, savedMode, type Mode } from './mode'
import { KV } from '../components/ui'
import '../styles/landing.css'

const steps = [
  {
    title: '추천 업체와 근거 확인',
    problem: '구매 담당자는 기존 거래처의 공급 이력과 신규 후보의 자료를 따로 찾아봐요. 확인한 사실과 아직 물어봐야 할 조건을 따로 정리해야 해요.',
    text: '벤핏은 품목별 공급사 후보와 추천에 사용한 근거를 함께 보여줘요. 확인이 필요한 납기나 인증 조건은 해당 항목에 표시해요.',
  },
  {
    title: '견적요청 메일 검토',
    problem: '품목과 수량은 구매요청서에 있고, 수신자와 발송 이력은 공급사별 발송 건에 있어요. 메일을 작성할 때 두 정보를 오가며 확인해요.',
    text: '벤핏은 요청 품목과 회신 기한을 담아 업체별 메일 초안을 준비해요. 구매 담당자는 수신자와 본문을 확인하고 발송을 승인해요.',
  },
  {
    title: '같은 수량으로 견적 비교',
    problem: '공급사마다 단가, 납기, 최소주문수량을 쓰는 방식이 달라요. 단가만 보고 고르면 요청량보다 많이 주문해야 하거나 납기가 늦을 수 있어요.',
    text: '벤핏은 같은 요청 수량을 기준으로 견적을 나란히 보여줘요. 수량을 충족하는 업체만 골라 보거나, 비교표에서 회신 원본을 열 수 있어요.',
  },
  {
    title: '승인한 견적을 ERP로 전달',
    problem: '선정 견적에서 업체, 수량, 단가를 다시 찾아 ERP에 옮기고, 전달이 끝났는지도 별도로 확인해요.',
    text: '구매 담당자가 벤핏에서 최종 견적 묶음을 검토하고 전송을 승인해요. ERP가 받은 결과를 확인한 뒤 구매 담당자가 ERP에서 발주를 확정해요.',
  },
]

function StartLink() {
  return <a className="landing-cta" href="#/login">벤핏 시작하기<span aria-hidden="true">→</span></a>
}

function LandingModePicker() {
  const [mode, setMode] = useState<Mode>(() => savedMode() === 'team dark' ? 'team dark' : '')

  useLayoutEffect(() => {
    if (savedMode() !== 'team light') return
    document.documentElement.dataset.theme = ''
    return () => { document.documentElement.dataset.theme = savedMode() }
  }, [])

  return (
    <div className="landing-modes" role="group" aria-label="화면 모드">
      {MODES.filter(({ value }) => value !== 'team light').map(({ value, label }) => (
        <button key={value} type="button" aria-pressed={mode === value} onClick={() => {
          applyMode(value)
          setMode(value)
        }}>{label}</button>
      ))}
    </div>
  )
}

const sampleQuote: Extract<Card, { type: 'table' }> = {
  id: 'landing-quote',
  type: 'table',
  title: '공급사 회신 비교',
  meta: '글라스 리프트 핀 20 EA',
  columns: ['업체', '단가', '납기', '최소주문수량'],
  rows: [
    { cells: ['공급사 A', '98,000원', '1월 23일', '10 EA'], source: { title: '공급사 A 예시 회신', lines: ['글라스 리프트 핀 20 EA 공급 가능', '단가 98,000원 (부가세 별도)', '1월 23일 납품 예정, 최소 주문 10 EA'] } },
    { cells: ['공급사 B', '101,000원', '1월 27일', '30 EA'], source: { title: '공급사 B 예시 회신', lines: ['최소 주문 30 EA', '단가 101,000원 (부가세 별도)', '1월 27일 납품 예정'] } },
  ],
  notes: ['공급사 B는 요청 수량보다 최소주문수량이 많아요.'],
}

const previewCards: Record<number, Card> = {
  0: { id: 'landing-vendors', type: 'vendors', title: '품목별 공급사 추천', columns: ['확인 내용'], actions: [], rows: [
    { code: 'A', name: '공급사 A', sub: '기존 거래처', verdict: 'ok', cells: ['품목 공급 이력 확인'], selectable: false, selected: false, evidence: [{ title: '공급 이력', verdict: 'ok', source: 'VDF 예시 ERP 단가표' }] },
    { code: 'B', name: '공급사 B', sub: '신규 후보', verdict: 'unknown', cells: ['납기 확인 필요'], selectable: false, selected: false, evidence: [{ title: '납기', verdict: 'unknown', source: '공급사 회신으로 확인' }] },
  ] },
  1: { id: 'landing-mail', type: 'mail', title: '공급사 A 견적요청 메일 초안', vendor: '공급사 A', to: 'sales@supplier-a.example', subject: '[VDF] 글라스 리프트 핀 견적 요청', body: '글라스 리프트 핀 20 EA의 견적을 요청해요.\n희망 입고일은 1월 24일이에요. 단가, 납기, 최소주문수량을 회신해 주세요.', version: 1, kind: 'rfq', status: 'draft', actions: [] },
  3: { id: 'landing-receipt', type: 'result', title: 'ERP 전송 결과', tone: 'ok', rows: [
    { label: '품목', value: '글라스 리프트 핀 20 EA' }, { label: '선정 견적', value: '공급사 A, 단가 98,000원' }, { label: '접수 상태', value: '승인 후 ERP 접수 완료' },
  ], note: '가상 접수 결과예요. 발주는 ERP에서 확정해요.' },
}

function CardPreview({ card, compare = false }: { card: Card; compare?: boolean }) {
  const [panel, setPanel] = useState<PanelRef | null>(null)
  const [showEligible, setShowEligible] = useState(false)
  const sourceHeading = useRef<HTMLHeadingElement>(null)
  const sourceTrigger = useRef<HTMLElement | null>(null)
  const filterId = useId()
  const quote = compare && showEligible
    ? { ...sampleQuote, rows: sampleQuote.rows.slice(0, 1), notes: ['요청 수량 20 EA를 충족하는 견적 1건'] }
    : card
  const source = panel && panelFor(quote, panel.key, ' / ')

  useEffect(() => {
    if (panel) sourceHeading.current?.focus({ preventScroll: true })
  }, [panel])

  const closeSource = () => {
    setPanel(null)
    sourceTrigger.current?.focus()
  }

  return (
    <div className="landing-quote">
      {compare && <label className="landing-filter" htmlFor={filterId}>
        <input id={filterId} type="checkbox" checked={showEligible} onChange={(event) => {
          setShowEligible(event.target.checked)
          setPanel(null)
        }} />
        요청 수량 충족 업체만 보기
      </label>}
      <CardView card={quote} busy={false} panel={panel} onAct={() => {}} onSend={() => {}} onPanel={(next) => {
        sourceTrigger.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
        setPanel(next)
      }} />
      {source && (
        <div className="landing-source" onKeyDown={(event) => { if (event.key === 'Escape') closeSource() }}>
          <div className="landing-source-head"><h4 ref={sourceHeading} tabIndex={-1}>{source.title}</h4><button type="button" onClick={closeSource}>닫기</button></div>
          {source.body}
        </div>
      )}
    </div>
  )
}

const dialogue = [
  { role: 'user', text: '증착기에 쓸 글라스 리프트 핀 20개가 필요해요.' },
  { role: 'assistant', text: '핀의 지름과 길이, 언제까지 필요한지 알려주세요.' },
  { role: 'user', text: '지름 6mm, 길이 120mm예요. 1월 24일까지 필요해요.' },
  { role: 'review', text: 'ERP에서 일치하는 품목을 찾았어요. 아래 내용으로 등록할 수 있어요.' },
  { role: 'result', text: '구매요청을 ERP에 등록했어요.' },
] as const

const requestSteps = [
  {
    title: '필요한 품목을 채팅에 적어요',
    text: '현장에서 쓰는 이름과 수량으로 요청을 시작해요. 벤핏이 등록에 필요한 규격과 희망 입고일을 물어요.',
  },
  {
    title: 'ERP 품목과 등록 내용을 확인해요',
    text: '규격과 희망 입고일을 답하면, 벤핏이 ERP에서 찾은 품목코드와 주문 단위를 확인 카드에 정리해요.',
  },
  {
    title: '구매요청 번호를 채팅에서 확인해요',
    text: '요청자가 확인 카드에서 등록을 누르면, ERP가 발급한 구매요청 번호와 접수 상태가 채팅에 표시돼요.',
  },
]

type StoryStep = { title: string; text: string; problem?: string; context?: string }

const story: StoryStep[] = [
  ...requestSteps.map((step) => ({ ...step, context: '요청 부서' })),
  ...steps.map((step) => ({ ...step, context: '구매팀' })),
]

const problemSteps = [
  {
    title: '빠진 정보를 다시 물어요',
    text: '메시지에 규격이나 희망 입고일이 빠져 있으면 요청자에게 다시 묻고 답을 기다려요.',
    screenTitle: '현장 메신저',
  },
  {
    title: 'ERP에서 맞는 품목을 찾아요',
    text: '현장에서 쓰는 이름으로 검색하고, 비슷한 품목의 규격을 대조해 품목코드와 주문 단위를 확인해요.',
    screenTitle: 'ERP 품목 검색',
  },
  {
    title: 'ERP 양식에 옮겨 적어요',
    text: '메시지와 품목 목록을 번갈아 보며 품목코드, 수량, 희망 입고일을 구매요청 양식에 하나씩 입력해요.',
    screenTitle: 'ERP 구매요청 양식',
  },
]
const itemReview: Card = {
  id: 'landing-item-review',
  type: 'erp_item',
  title: 'ERP 품목 확인',
  rows: [
    { label: '품목코드', value: 'MAT-100110' },
    { label: '규격', value: '지름 6mm, 길이 120mm' },
    { label: '수량', value: '20 EA' },
    { label: '희망 입고일', value: '1월 24일' },
  ],
  actions: [{ id: 'register', label: '등록', kind: 'primary' }],
}
const requestReceipt: Card = {
  id: 'landing-request-receipt',
  type: 'result',
  title: '가상 ERP 접수 결과',
  tone: 'ok',
  rows: [
    { label: '구매요청 번호', value: 'PR-EX01' },
    { label: '진행 상태', value: '등록 완료' },
  ],
}

function RequestScreen({ phase }: { phase: number }) {
  const [user, assistant] = dialogue.slice(phase * 2, phase * 2 + 2)
  const reply = assistant ?? user
  const card = phase === 1 ? itemReview : phase === 2 ? requestReceipt : null
  const mascot = phase === 1 ? 'awaiting-approval' : phase === 2 ? 'completed' : 'idle'

  return (
    <>
      {phase < 2
        ? <p className="msg-user"><span className="sr">요청자 </span>{user.text}</p>
        : <p className="msg-event">요청자가 등록을 눌렀어요.</p>}
      <div className="msg-ai">
        <span className="ai-mark" data-m={mascot} aria-hidden="true" />
        <div className="ai-body">
          <p><span className="sr">벤핏 </span>{reply.text}</p>
          {card && <CardView card={card} busy panel={null} onAct={() => {}} onSend={() => {}} onPanel={() => {}} />}
        </div>
      </div>
    </>
  )
}

function StoryScreen({ index }: { index: number }) {
  const buyingStep = index - requestSteps.length
  const isRequest = buyingStep < 0
  const card = buyingStep === 2 ? sampleQuote : previewCards[buyingStep]
  return (
    <div className="landing-screen landing-story-screen" role="region" aria-label={story[index].title + ' 목업 화면'}>
      <div className="landing-screen-bar">
        <b><img src="/brand/logo/venfit-favicon-32.svg" alt="" width="24" height="24" />Ven:Fit</b>
      </div>
      <div className="landing-story-workspace">
        <div className="landing-story-sidebar" aria-hidden="true">
          <span>{isRequest ? '요청 부서' : '구매팀'}</span>
          <b>{isRequest ? '새 구매요청' : '구매 브리핑'}</b>
          <span>{isRequest ? '내 구매요청' : 'PR-EX01'}</span>
        </div>
        <div className="landing-story-main">
          <div className="landing-story-thread-title">
            <b>{isRequest && index === 0 ? '새 구매요청' : '글라스 리프트 핀 구매요청'}</b>
            {index >= 2 && <span className="mono muted">PR-EX01</span>}
          </div>
          <div className="landing-chat-thread">
            {isRequest ? <RequestScreen phase={index} /> : <CardPreview card={card} compare={buyingStep === 2} />}
          </div>
          <div className="landing-story-composer" aria-hidden="true">벤핏에게 쓰기 <span>↑</span></div>
        </div>
      </div>
    </div>
  )
}

function ProblemScreen({ index }: { index: number }) {
  const title = problemSteps[index].screenTitle
  return (
    <div className="landing-screen" role="region" aria-label={title + ' 예시'}>
      <div className="landing-screen-bar"><b>{title}</b></div>
      {index === 0 && (
        <div className="landing-chat-thread">
          <p className="msg-user"><span className="sr">요청자 </span>설비 교체용 부품 20개가 필요해요.</p>
          <p className="landing-problem-reply"><span className="sr">등록 담당자 </span>정확한 규격과 희망 입고일을 알려주세요.</p>
          <span className="landing-problem-state">회신 대기</span>
        </div>
      )}
      {index === 1 && (
        <div className="landing-problem-preview">
          <div className="landing-problem-field"><span>품목명 검색</span><b>현장에서 쓰는 품목명</b></div>
          <div className="tbl-wrap">
            <table className="num">
              <thead><tr><th scope="col">품목코드</th><th scope="col">규격</th><th scope="col">단위</th></tr></thead>
              <tbody>
                <tr><td>MAT-100110</td><td>6 × 120 mm</td><td>EA</td></tr>
                <tr><td>MAT-100113</td><td>8 × 120 mm</td><td>EA</td></tr>
              </tbody>
            </table>
          </div>
          <span className="landing-problem-state">규격 대조 필요</span>
        </div>
      )}
      {index === 2 && (
        <div className="landing-problem-preview">
          <div className="landing-problem-form"><KV rows={[
            ['품목코드', 'MAT-100110'],
            ['수량', '20 EA'],
            ['희망 입고일', '1월 24일'],
          ]} /></div>
          <span className="landing-problem-state">양식에 직접 입력</span>
        </div>
      )}
    </div>
  )
}

function StoryCopy({ step }: { step: StoryStep }) {
  return (
    <div className="landing-story-copy">
      {step.context && <p className="landing-story-context">{step.context}</p>}
      <h3>{step.title}</h3>
      {step.problem && <p>{step.problem}</p>}
      <p>{step.text}</p>
    </div>
  )
}

function ScrollStory({ scrollRoot, label, items, renderScreen }: {
  scrollRoot: RefObject<HTMLDivElement | null>
  label: string
  items: StoryStep[]
  renderScreen: (index: number) => ReactNode
}) {
  const [active, setActive] = useState(0)
  const list = useRef<HTMLOListElement>(null)
  const stage = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const root = scrollRoot.current
    const chapters = list.current
    const preview = stage.current
    if (!root || !chapters || !preview) return

    const update = () => {
      if (!preview.offsetWidth) return
      const readingLine = root.getBoundingClientRect().top + root.clientHeight * 0.46
      const index = Array.from(chapters.children).findIndex((chapter) => chapter.getBoundingClientRect().bottom > readingLine)
      setActive(index === -1 ? chapters.children.length - 1 : index)
    }
    let frame = 0
    const onScroll = () => {
      if (frame) return
      frame = requestAnimationFrame(() => {
        frame = 0
        update()
      })
    }
    update()
    const resize = new ResizeObserver(onScroll)
    resize.observe(preview)
    resize.observe(root)
    root.addEventListener('scroll', onScroll, { passive: true })
    return () => {
      root.removeEventListener('scroll', onScroll)
      resize.disconnect()
      cancelAnimationFrame(frame)
    }
  }, [scrollRoot])

  return (
    <section className="landing-story" aria-label={label}>
      <ol className="landing-story-steps" ref={list}>
        {items.map((step, index) => (
          <li key={step.title}>
            <div className="landing-story-chapter">
              <StoryCopy step={step} />
              {renderScreen(index)}
            </div>
          </li>
        ))}
      </ol>
      <div className="landing-story-stage" ref={stage}>
        <div className="landing-story-scene" key={active}>
          <StoryCopy step={items[active]} />
          {renderScreen(active)}
        </div>
      </div>
    </section>
  )
}

export function Landing() {
  const scrollRoot = useRef<HTMLDivElement>(null)
  const pageStart = useRef<HTMLElement>(null)
  const problemHeading = useRef<HTMLHeadingElement>(null)
  const trustHeading = useRef<HTMLHeadingElement>(null)

  const navigateTo = (target: HTMLElement | null) => {
    target?.scrollIntoView()
    target?.focus({ preventScroll: true })
  }
  return (
    <div className="landing" id="venfit-landing" ref={scrollRoot}>
      <header className="landing-header landing-wrap" ref={pageStart} tabIndex={-1}>
        <span><img src="/brand/logo/venfit-favicon-32.svg" width="28" height="28" alt="" />Ven:Fit</span>
        <nav aria-label="랜딩페이지 탐색">
          <button type="button" onClick={() => navigateTo(problemHeading.current)}>구매 업무의 변화</button>
          <button type="button" onClick={() => navigateTo(trustHeading.current)}>도입 안내</button>
          <a href="#/login">로그인 <span aria-hidden="true">↗</span></a>
        </nav>
        <LandingModePicker />
      </header>
      <main>
        <section className="landing-hero landing-wrap">
          <div className="landing-hero-copy">
            <p className="landing-kicker">제조기업을 위한 구매 AI</p>
            <h1>구매요청,<br />채팅으로 관리해요</h1>
            <p>필요한 부품을 말하면 벤핏이 빠진 조건을 묻고 ERP에 등록할 내용을 정리해요.</p>
            <StartLink />
          </div>
          <div className="landing-hero-stage">
            <div className="landing-mascot" aria-hidden="true" dangerouslySetInnerHTML={{ __html: MASCOT }} />
            <div className="landing-chat-bar"><b>구매요청</b></div>
            <div className="landing-chat-thread">
              <p className="msg-user"><span className="sr">요청자: </span>{dialogue[0].text}</p>
              <div className="msg-ai">
                <span className="ai-mark" data-m="idle" aria-hidden="true" />
                <p><span className="sr">벤핏: </span>{dialogue[1].text}</p>
              </div>
            </div>
          </div>
        </section>
        <section className="landing-problem landing-wrap">
          <h2 tabIndex={-1} ref={problemHeading}>구매요청 한 건을 등록할 때도<br />메시지와 ERP를 오가요</h2>
          <p>현장에서 필요한 물품을 메시지로 보내면, 등록을 맡은 사람이 그 내용을 ERP 구매요청 양식에 맞게 정리해야 해요.</p>
          <ScrollStory scrollRoot={scrollRoot} label="현업 구매요청의 문제" items={problemSteps} renderScreen={(index) => <ProblemScreen index={index} />} />
        </section>
        <section className="landing-transition landing-wrap">
          <h2>벤핏에서는 구매요청을<br />채팅으로 등록해요</h2>
        </section>
        <div className="landing-wrap"><ScrollStory scrollRoot={scrollRoot} label="벤핏 구매 업무 흐름" items={story} renderScreen={(index) => <StoryScreen index={index} />} /></div>
        <section className="landing-trust landing-wrap">
          <h2 tabIndex={-1} ref={trustHeading}>도입 전에 확인할 내용</h2>
          <details>
            <summary>기존 ERP와 어떻게 연결하나요?</summary>
            <p>고객사 환경에 설치한 벤핏 연동 모듈을 ERP의 공식 API나 사내 연계 시스템에 연결해요. 도입 전에 ERP 제품과 버전, 인증 방식, 사용할 조회·등록 기능을 확인하고 품목코드, 주문 단위, 사업장과 필수 입력 항목을 맞춰요.</p>
            <p>벤핏은 ERP에서 품목 기준정보와 구매요청 상태를 조회해요. 요청자가 확인한 구매요청과 구매 담당자가 승인한 견적 정보를 ERP로 보내고, ERP가 발급한 구매요청 번호와 견적 접수번호를 벤핏에서 보여줘요.</p>
          </details>
          <details>
            <summary>메일과 ERP 전송은 누가 승인하나요?</summary>
            <p>요청자가 품목, 수량, 희망 입고일을 확인해 구매요청을 등록해요. 구매 담당자는 공급사 메일의 수신자와 본문, 첨부를 검토한 뒤 발송을 승인하고, 최종 견적을 확인한 뒤 ERP 전송을 승인해요. 발주는 고객사의 결재 절차에 따라 ERP에서 확정해요.</p>
          </details>
          <details>
            <summary>구매 데이터는 어디에 보관하나요?</summary>
            <p>벤핏과 구매 데이터 저장소는 고객사별로 분리된 전용 환경에 설치해요. 구매요청, 거래 내역, 견적, 채팅 기록은 해당 고객사 환경에 보관해요. 벤핏의 공통 서버는 공개 공급사 정보와 공통 용어집을 배포하는 데 사용해요.</p>
            <p>도입 시 고객사 보안 정책에 맞춰 역할별 접근 권한, 전송·저장 암호화, 감사 로그와 백업의 보관 기준을 확인해요.</p>
          </details>
          <details>
            <summary>어떤 데이터가 고객사 환경 밖으로 나가나요?</summary>
            <p>견적요청 메일은 구매 담당자가 승인한 본문과 첨부를 지정한 공급사에 보내요. 외부 AI 서비스를 사용하는 구성에서는 답변 생성에 쓰이는 입력과 업무 정보가 해당 서비스에서 처리될 수 있어요.</p>
            <p>도입 전에 외부 서비스로 보낼 데이터 항목, 처리 지역, 로그와 보관 조건을 확인하고 고객사 보안 정책에 맞춰 연동 범위를 정해요.</p>
          </details>
        </section>
        <section className="landing-close landing-wrap"><h2>첫 구매요청을 채팅으로 시작해 보세요</h2><StartLink /></section>
      </main>
      <footer className="landing-wrap landing-footer"><span>Ven:Fit 제조기업 구매 업무 지원</span><button className="landing-secondary" type="button" onClick={() => navigateTo(pageStart.current)}>페이지 처음으로</button></footer>
    </div>
  )
}
