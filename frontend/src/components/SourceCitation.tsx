import { BookOpen, Clipboard, Wrench } from 'lucide-react'
import { Citation } from '../types'

const SOURCE_ICONS = {
  manual: BookOpen,
  sop: Clipboard,
  resolution: Wrench,
}

const SOURCE_COLORS = {
  manual: 'text-blue-400',
  sop: 'text-purple-400',
  resolution: 'text-green-400',
}

const SOURCE_BG = {
  manual: 'bg-blue-950 border-blue-800',
  sop: 'bg-purple-950 border-purple-800',
  resolution: 'bg-green-950 border-green-800',
}

interface Props {
  citation: Citation
  onClick?: () => void
}

export function SourceCitation({ citation, onClick }: Props) {
  const Icon = SOURCE_ICONS[citation.source_type] || BookOpen
  const color = SOURCE_COLORS[citation.source_type] || 'text-gray-400'
  const bg = SOURCE_BG[citation.source_type] || 'bg-gray-900 border-gray-700'
  const pct = Math.round(citation.relevance_score * 100)

  return (
    <div
      className={`border rounded p-2.5 cursor-pointer hover:opacity-90 transition-opacity ${bg}`}
      onClick={onClick}
    >
      <div className="flex items-start gap-2">
        <Icon className={`w-3.5 h-3.5 mt-0.5 flex-shrink-0 ${color}`} />
        <div className="flex-1 min-w-0">
          <p className="text-xs font-medium text-gray-200 leading-tight truncate">{citation.title}</p>
          <p className="text-xs text-gray-500 mt-0.5 uppercase tracking-wide">{citation.source_type}</p>
          <div className="mt-1.5 flex items-center gap-2">
            <div className="flex-1 bg-gray-800 rounded-full h-1">
              <div
                className={`h-1 rounded-full ${color.replace('text-', 'bg-')}`}
                style={{ width: `${pct}%` }}
              />
            </div>
            <span className="text-xs text-gray-500 font-mono">{pct}%</span>
            {citation.verified && (
              <span className="text-xs text-green-500">✓</span>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
