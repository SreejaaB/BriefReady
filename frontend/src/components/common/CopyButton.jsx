import { useEffect, useRef, useState } from 'react'
import { Check, Copy } from 'lucide-react'
import Button from './Button.jsx'
import { copyText } from '../../utils/clipboard.js'

// getText is called at click time so the latest edits are copied.
// Feedback: the label changes to "Copied to clipboard" and is announced politely.
export default function CopyButton({ getText, label = 'Copy', srLabel, variant = 'secondary', size = 'sm', title, describedBy }) {
  const [state, setState] = useState('idle') // idle | copied | error
  const timer = useRef(null)

  useEffect(() => () => clearTimeout(timer.current), [])

  async function handleClick() {
    try {
      await copyText(getText())
      setState('copied')
    } catch {
      setState('error')
    }
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setState('idle'), 2200)
  }

  const text = state === 'copied' ? 'Copied to clipboard' : state === 'error' ? 'Copy failed' : label
  return (
    <Button
      variant={variant}
      size={size}
      icon={state === 'copied' ? Check : Copy}
      onClick={handleClick}
      title={title}
      aria-describedby={describedBy}
      aria-label={srLabel && state === 'idle' ? srLabel : undefined}
      className={state === 'copied' ? 'text-teal-800 ring-teal-600/40' : ''}
    >
      <span aria-live="polite">{text}</span>
    </Button>
  )
}
