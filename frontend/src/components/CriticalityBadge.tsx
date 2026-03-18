import clsx from 'clsx'

const STYLES = {
  critical: 'bg-red-950 text-red-400 border-red-800',
  high: 'bg-orange-950 text-orange-400 border-orange-800',
  medium: 'bg-yellow-950 text-yellow-400 border-yellow-800',
  low: 'bg-green-950 text-green-400 border-green-800',
}

const LABELS = {
  critical: '⬛ CRITICAL',
  high: '🔶 HIGH',
  medium: '🟡 MEDIUM',
  low: '🟢 LOW',
}

export function CriticalityBadge({ criticality }: { criticality: string }) {
  const style = STYLES[criticality as keyof typeof STYLES] || STYLES.low
  const label = LABELS[criticality as keyof typeof LABELS] || criticality.toUpperCase()
  return (
    <span className={clsx('inline-flex items-center px-2 py-0.5 rounded border text-xs font-semibold tracking-wide', style)}>
      {label}
    </span>
  )
}
