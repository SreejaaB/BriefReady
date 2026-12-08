import { UserPen } from 'lucide-react'
import { Badge } from './Badge.jsx'

// Marks content the user changed. Generated content carries no per-item badge:
// one AI notice at the top of the workspace covers every generated item.
export default function SourceBadge({ edited = false, added = false }) {
  if (added) return <Badge className="bg-navy-50 text-navy-800 ring-navy-200" icon={UserPen}>Added by you</Badge>
  if (edited) return <Badge className="bg-navy-50 text-navy-800 ring-navy-200" icon={UserPen}>Edited</Badge>
  return null
}
