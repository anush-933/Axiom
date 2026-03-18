import clsx from 'clsx'

const STYLES = {
  operational: 'bg-green-950 text-green-400 border-green-800',
  degraded: 'bg-yellow-950 text-yellow-400 border-yellow-800',
  under_maintenance: 'bg-blue-950 text-blue-400 border-blue-800',
  offline: 'bg-red-950 text-red-400 border-red-800',
}

const DOTS = {
  operational: 'bg-green-500 animate-pulse',
  degraded: 'bg-yellow-500',
  under_maintenance: 'bg-blue-500',
  offline: 'bg-red-500',
}

export function StatusBadge({ status }: { status: string }) {
  const style = STYLES[status as keyof typeof STYLES] || STYLES.offline
  const dot = DOTS[status as keyof typeof DOTS] || 'bg-gray-500'
  return (
    <span className={clsx('inline-flex items-center gap-1.5 px-2 py-0.5 rounded border text-xs font-medium', style)}>
      <span className={clsx('w-1.5 h-1.5 rounded-full', dot)} />
      {status.replace('_', ' ').toUpperCase()}
    </span>
  )
}
