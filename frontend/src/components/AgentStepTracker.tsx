import clsx from 'clsx'

const NODE_LABELS: Record<string, string> = {
  intent_classifier: 'Intent Classification',
  equipment_resolver: 'Equipment Resolver',
  alarm_enricher: 'Alarm Enrichment',
  multi_source_retriever: 'Knowledge Retrieval',
  safety_guardrail: 'Safety Check',
  fault_diagnoser: 'Fault Diagnosis',
  maintenance_history: 'History Lookup',
  response_assembler: 'Response Assembly',
}

interface Props {
  agentPath: string[]
  currentNode?: string
  isRunning?: boolean
}

export function AgentStepTracker({ agentPath, currentNode, isRunning }: Props) {
  const allNodes = [
    'intent_classifier',
    'equipment_resolver',
    'alarm_enricher',
    'multi_source_retriever',
    'safety_guardrail',
    'fault_diagnoser',
    'response_assembler',
  ]

  return (
    <div className="space-y-1">
      {allNodes.map((node) => {
        const completed = agentPath.includes(node)
        const active = currentNode === node || (isRunning && !completed && agentPath.length > 0 && allNodes.indexOf(node) === agentPath.length)
        const label = NODE_LABELS[node] || node

        return (
          <div key={node} className="flex items-center gap-2">
            <div className={clsx(
              'w-2 h-2 rounded-full flex-shrink-0 transition-all',
              completed ? 'bg-green-500' :
              active ? 'bg-orange-400 animate-pulse' :
              'bg-gray-700'
            )} />
            <span className={clsx(
              'text-xs',
              completed ? 'text-gray-300' :
              active ? 'text-orange-400' :
              'text-gray-600'
            )}>
              {label}
            </span>
            {completed && <span className="text-xs text-green-600 ml-auto">✓</span>}
          </div>
        )
      })}
    </div>
  )
}
