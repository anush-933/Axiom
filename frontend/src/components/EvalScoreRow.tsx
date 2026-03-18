interface Props {
  faithfulness?: number
  safety?: number
  completeness?: number
}

function ScoreBar({ label, value, color }: { label: string; value: number; color: string }) {
  const pct = Math.round(value * 100)
  return (
    <div className="flex items-center gap-2">
      <span className="text-xs text-gray-500 w-20 flex-shrink-0">{label}</span>
      <div className="flex-1 bg-gray-800 rounded-full h-1.5">
        <div className={`h-1.5 rounded-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs font-mono text-gray-400 w-8 text-right">{pct}%</span>
    </div>
  )
}

export function EvalScoreRow({ faithfulness, safety, completeness }: Props) {
  if (!faithfulness && !safety && !completeness) return null
  return (
    <div className="mt-2 pt-2 border-t border-gray-800 space-y-1">
      {faithfulness !== undefined && (
        <ScoreBar label="Faithful" value={faithfulness} color={faithfulness > 0.7 ? 'bg-green-500' : faithfulness > 0.4 ? 'bg-yellow-500' : 'bg-red-500'} />
      )}
      {safety !== undefined && (
        <ScoreBar label="Safety" value={safety} color={safety > 0.7 ? 'bg-green-500' : 'bg-orange-500'} />
      )}
      {completeness !== undefined && (
        <ScoreBar label="Complete" value={completeness} color={completeness > 0.7 ? 'bg-blue-500' : 'bg-yellow-500'} />
      )}
    </div>
  )
}
