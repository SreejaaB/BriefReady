import { ClipboardPaste, MessagesSquare, ScanSearch } from 'lucide-react'

// The three workflow steps, shared by the landing page and the How it works dialog.
export const STEPS = [
  { icon: ClipboardPaste, title: 'Paste your request', text: 'Drop in the client’s message from an email, chat or meeting notes.' },
  { icon: ScanSearch, title: 'Understand the requirements', text: 'See what is confirmed, unclear, missing or contradictory, linked to the client’s own words.' },
  { icon: MessagesSquare, title: 'Clarify and build', text: 'Send prioritised questions, then refine the brief and checklist.' },
]
