import { useEffect, useRef, useState } from 'react'
import type { Mascot } from '../../shared/contract'
import { desktop, type DesktopNotice } from './desktop'
import { applyMode, savedMode } from './mode'

const faceOf: Record<DesktopNotice['kind'], Mascot> = { reply: 'completed', wait: 'awaiting-approval', check: 'needs-review' }
const ACTS = ['hop', 'stroll', 'think', 'look'] as const

// 눈을 깜박이려면 SVG를 직접 그려야 해서(배경 이미지는 눈만 움직일 수 없음) 모드·표정별 SVG를 받아 둠
const setOf = () => { const t = document.documentElement.dataset.theme ?? ''; return t.includes('dark') ? 'dark' : t.includes('light') ? 'light' : 'default' }
const svgCache = new Map<string, Promise<string>>()
function useMascotSvg(set: string, face: Mascot) {
  const [svg, setSvg] = useState('')
  useEffect(() => {
    const url = `/brand/mascot/${set}/${face}.svg`
    if (!svgCache.has(url)) svgCache.set(url, fetch(url).then((r) => r.text()))
    let live = true
    svgCache.get(url)!.then((t) => { if (live) setSvg(t) }).catch(() => {})
    return () => { live = false }
  }, [set, face])
  return svg
}

// 데스크톱 오버레이(#/buddy): 앱 창 밖에서 마스코트가 혼자 놀다가, 알림이 오면 말풍선을 띄움.
// 마스코트나 말풍선을 누르면 벤핏 앱 창으로 돌아감
export function Buddy() {
  const [notices, setNotices] = useState<DesktopNotice[]>([])
  const [bubble, setBubble] = useState(false)
  const [act, setAct] = useState<string>('')
  const [set, setSet] = useState(setOf)
  const hide = useRef<ReturnType<typeof setTimeout>>(undefined)

  useEffect(() => {
    document.documentElement.classList.add('buddy-page')
    const sync = () => { applyMode(savedMode()); setSet(setOf()) } // 앱 창에서 모드를 바꾸면 따라감
    addEventListener('storage', sync)
    desktop?.onNotice((n) => {
      setNotices((list) => [n, ...list.filter((x) => x.id !== n.id)])
      setBubble(true)
      setAct('hop')
      clearTimeout(hide.current)
      hide.current = setTimeout(() => setBubble(false), 12_000)
    })
    return () => removeEventListener('storage', sync)
  }, [])

  // 혼자 노는 동작: 몇 초마다 깡충·산책·생각·두리번 중 하나
  useEffect(() => {
    let t: ReturnType<typeof setTimeout>
    const next = () => {
      t = setTimeout(() => { setAct(ACTS[Math.floor(Math.random() * ACTS.length)]); next() }, 5000 + Math.random() * 4000)
    }
    next()
    return () => clearTimeout(t)
  }, [])

  const latest = notices[0]
  const open = (href?: string) => {
    desktop?.open(href)
    desktop?.hover(false)
    setNotices([])
    setBubble(false)
  }
  // 끌어서 옮기기: 4px 넘게 움직이면 끌기, 아니면 클릭. 끄는 동안은 마우스가 잠깐 벗어나도 클릭 통과로 바꾸지 않음
  const drag = useRef<{ x: number; y: number; moved: boolean } | null>(null)
  const dragged = useRef(false)
  const [dragging, setDragging] = useState(false)
  const grab = {
    onPointerDown: (e: React.PointerEvent<HTMLButtonElement>) => {
      if (e.button !== 0) return
      e.currentTarget.setPointerCapture(e.pointerId)
      drag.current = { x: e.screenX, y: e.screenY, moved: false }
      desktop?.drag('start')
    },
    onPointerMove: (e: React.PointerEvent<HTMLButtonElement>) => {
      const d = drag.current
      if (!d) return
      const dx = e.screenX - d.x
      const dy = e.screenY - d.y
      if (!d.moved && Math.hypot(dx, dy) < 4) return
      if (!d.moved) { d.moved = true; setDragging(true); setAct('') }
      desktop?.drag('move')
    },
    onPointerUp: () => {
      dragged.current = !!drag.current?.moved
      if (dragged.current) desktop?.drag('end')
      drag.current = null
      setDragging(false)
    },
  }
  const hit = { onMouseEnter: () => desktop?.hover(true), onMouseLeave: () => { if (!drag.current) desktop?.hover(false) } }
  const face: Mascot = latest ? faceOf[latest.kind] : act === 'think' ? 'thinking' : 'idle'
  const svg = useMascotSvg(set, face)

  return (
    <div className="buddy">
      {bubble && latest && (
        <button type="button" className="buddy-bubble" key={latest.id} {...hit} onClick={() => open(latest.href)}>
          <b>{latest.title}</b>
          <span>{latest.text}</span>
          {notices.length > 1 && <small>외 {notices.length - 1}건</small>}
        </button>
      )}
      <button
        type="button"
        className={`buddy-mascot ${dragging ? 'dragging' : act}`}
        aria-label={latest ? `벤핏 열기, 새 알림 ${notices.length}건` : '벤핏 열기'}
        title="눌러서 열기 · 끌어서 옮기기"
        {...hit}
        {...grab}
        onClick={() => { if (dragged.current) { dragged.current = false; return } open(latest?.href) }}
        onAnimationEnd={(e) => { if (e.target === e.currentTarget) setAct('') }}
      >
        <span className="buddy-face" aria-hidden="true" dangerouslySetInnerHTML={{ __html: svg }} />
        {notices.length > 0 && <i className="buddy-badge">{notices.length}</i>}
      </button>
    </div>
  )
}
