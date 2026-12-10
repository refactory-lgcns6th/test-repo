import { useId, useState } from 'react'
import { IconAttach, IconSend } from './Icons'

type Props = {
  predictions: string[] // 지금 업무 단계의 추천 문장 (FEPART 6.5와 같은 목록)
  initialTyped?: string
  attach?: boolean
  disabled?: boolean
  placeholder?: string
  ghostWhenEmpty?: boolean // 빈 입력창에 첫 추천 문장을 통째로 보일지 (FEPART 6.7)
  onSend?: (text: string) => void
}

// FEPART 6.7 자동완성: 빈 입력창이면 첫 추천 문장을 통째로, 입력 중이면 이어지는 나머지를 회색으로 보이고 Tab으로 받는다
export function Composer({ predictions, initialTyped = '', attach = true, disabled, placeholder = '메시지를 입력해 주세요.', ghostWhenEmpty = true, onSend }: Props) {
  const [typed, setTyped] = useState(initialTyped)
  const [dismissed, setDismissed] = useState(false)
  const id = useId()
  const hit = dismissed || disabled || (!typed && !ghostWhenEmpty) ? undefined : predictions.find((p) => p.startsWith(typed) && p !== typed)
  const ghost = hit ? hit.slice(typed.length) : ''

  const send = () => {
    if (!typed.trim()) return
    onSend?.(typed)
    setTyped('')
    setDismissed(false)
  }

  return (
    <form className="composer" onSubmit={(e) => { e.preventDefault(); send() }} aria-disabled={disabled}>
      <label htmlFor={id} className="sr-only">메시지</label>
      <div className="composer-input">
        <div className="ghost" aria-hidden="true">
          <span className="ghost-typed">{typed}</span><span className="ghost-rest">{ghost}</span>
        </div>
        <textarea
          id={id}
          rows={1}
          value={typed}
          disabled={disabled}
          placeholder={ghost ? '' : placeholder}
          aria-describedby={`${id}-hint`}
          onChange={(e) => { setTyped(e.target.value); setDismissed(false) }}
          onKeyDown={(e) => {
            if (e.key === 'Tab' && hit && !e.nativeEvent.isComposing) { e.preventDefault(); setTyped(hit) }
            else if (e.key === 'Escape') setDismissed(true)
            else if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send() }
          }}
        />
        <span id={`${id}-hint`} className="sr-only">{hit ? `추천 문장: ${hit}. Tab 키로 입력` : ''}</span>
      </div>
      <div className="composer-tools">
        {attach ? (
          <button type="button" className="icon-btn" aria-label="파일 첨부" disabled={disabled}><IconAttach /></button>
        ) : <span />}
        <div className="composer-send">
          <button type="submit" className="send-btn" aria-label="보내기" disabled={disabled}><IconSend /></button>
          <span className="kbd-hint" style={{ visibility: ghost ? 'visible' : 'hidden' }}><kbd>Tab</kbd> 눌러 입력</span>
        </div>
      </div>
    </form>
  )
}
