import { useEffect, useRef, useState } from 'react'
import type { Mascot } from '../../shared/contract'
import { desktop, type DesktopNotice } from './desktop'
import { applyMode, savedMode } from './mode'

const faceOf: Record<DesktopNotice['kind'], Mascot> = { reply: 'completed', wait: 'awaiting-approval', check: 'needs-review' }
const ACTS = ['hop', 'stroll', 'think', 'look'] as const

// 데스크톱 오버레이(#/buddy): 앱 창 밖에서 마스코트가 혼자 놀다가, 알림이 오면 말풍선을 띄움.
// 마스코트나 말풍선을 누르면 벤핏 앱 창으로 돌아감
export function Buddy() {
  const [notices, setNotices] = useState<DesktopNotice[]>([])
  const [bubble, setBubble] = useState(false)
  const [act, setAct] = useState<string>('')
  const hide = useRef<ReturnType<typeof setTimeout>>(undefined)

  useEffect(() => {
    document.documentElement.classList.add('buddy-page')
    const sync = () => applyMode(savedMode()) // 앱 창에서 모드를 바꾸면 따라감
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
  const hit = { onMouseEnter: () => desktop?.hover(true), onMouseLeave: () => desktop?.hover(false) }
  const face: Mascot = latest ? faceOf[latest.kind] : act === 'think' ? 'thinking' : 'idle'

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
        className={`buddy-mascot ${act}`}
        aria-label={latest ? `벤핏 열기, 새 알림 ${notices.length}건` : '벤핏 열기'}
        {...hit}
        onClick={() => open(latest?.href)}
        onAnimationEnd={(e) => { if (e.target === e.currentTarget) setAct('') }}
      >
        <span className="ai-mark" data-m={face} aria-hidden="true" />
        {notices.length > 0 && <i className="buddy-badge">{notices.length}</i>}
      </button>
    </div>
  )
}
