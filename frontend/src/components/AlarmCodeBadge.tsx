import clsx from 'clsx'

interface Props {
  code: string
  severity: 'critical' | 'warning' | 'info'
  description?: string
}

const SEVERITY_STYLES = {
  critical: 'bg-red-950 text-red-400 border-red-800',
  warning: 'bg-amber-950 text-amber-400 border-amber-800',
  info: 'bg-blue-950 text-blue-400 border-blue-800',
}

const DOT_STYLES = {
  critical: 'bg-red-500',
  warning: 'bg-amber-500',
  info: 'bg-blue-500',
}

export function AlarmCodeBadge({ code, severity, description }: Props) {
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1.5 px-2 py-0.5 rounded border text-xs font-mono',
        SEVERITY_STYLES[severity] || SEVERITY_STYLES.info
      )}
      title={description}
    >
      <span className={clsx('w-1.5 h-1.5 rounded-full flex-shrink-0', DOT_STYLES[severity] || DOT_STYLES.info)} />
      {code}
    </span>
  )
}
