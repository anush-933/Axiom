import { useState, useRef, useEffect, useCallback } from 'react'
import axios from 'axios'
import { Send, RefreshCw, Zap } from 'lucide-react'
import { StreamingDiagnosis } from '../components/StreamingDiagnosis'
import { AgentStepTracker } from '../components/AgentStepTracker'
import { SourceCitation } from '../components/SourceCitation'
import { AlarmCodeBadge } from '../components/AlarmCodeBadge'
import { FeedbackWidget } from '../components/FeedbackWidget'
import { EvalScoreRow } from '../components/EvalScoreRow'
import { PromptVersionBadge } from '../components/PromptVersionBadge'
import { CriticalityBadge } from '../components/CriticalityBadge'
import { StatusBadge } from '../components/StatusBadge'
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from 'recharts'
import { Equipment, Citation, DiagnosisMessage } from '../types'

const SHORTCUTS = [
  'Machine not starting',
  'Overtemperature fault',
  'Unusual vibration',
  'Fluid leak detected',
]

const PIE_COLORS = { manual: '#3b82f6', sop: '#a855f7', resolution: '#22c55e' }

function generateId() {
  return 'session-' + Date.now().toString(36) + Math.random().toString(36).substr(2)
}

export function DiagnosePage() {
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [selectedAsset, setSelectedAsset] = useState<Equipment | null>(null)
  const [sessionId, setSessionId] = useState(() => generateId())
  const [messages, setMessages] = useState<DiagnosisMessage[]>([])
  const [input, setInput] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [agentPath, setAgentPath] = useState<string[]>([])
  const [currentNode, setCurrentNode] = useState<string>('')
  const [citations, setCitations] = useState<Citation[]>([])
  const [sourceCounts, setSourceCounts] = useState<Record<string, number>>({})
  const [alarmInput, setAlarmInput] = useState('')
  const [parsedAlarms, setParsedAlarms] = useState<string[]>([])
  const chatBottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    axios.get('/api/equipment').then(r => setEquipment(r.data)).catch(() => {})
  }, [])

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleAlarmInput = (val: string) => {
    setAlarmInput(val)
    const matches = val.match(/\b[A-Z]{1,5}-\d{2,4}\b/gi) || []
    setParsedAlarms([...new Set(matches)])
  }

  const newSession = () => {
    setSessionId(generateId())
    setMessages([])
    setAgentPath([])
    setCurrentNode('')
    setCitations([])
    setSourceCounts({})
    setParsedAlarms([])
    setAlarmInput('')
  }

  const sendMessage = useCallback(async (queryOverride?: string) => {
    const query = queryOverride || input.trim()
    if (!query || isStreaming) return

    setInput('')
    setIsStreaming(true)
    setAgentPath([])
    setCurrentNode('')
    setCitations([])

    // Add user message
    const userMsg: DiagnosisMessage = {
      role: 'user',
      content: query,
      session_id: sessionId,
      timestamp: new Date(),
    }
    setMessages(prev => [...prev, userMsg])

    // Add placeholder AXIOM message
    const axiomMsg: DiagnosisMessage = {
      role: 'axiom',
      content: '',
      session_id: sessionId,
      agent_path: [],
      citations: [],
      is_streaming: true,
      timestamp: new Date(),
    }
    setMessages(prev => [...prev, axiomMsg])

    let streamContent = ''
    let evalScores: DiagnosisMessage['eval_scores'] = {}
    let promptVersion = ''
    let latencyMs = 0
    let msgCitations: Citation[] = []
    let finalAgentPath: string[] = []

    try {
      const response = await fetch('/api/diagnose/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${localStorage.getItem('axiom_token')}`,
        },
        body: JSON.stringify({
          session_id: sessionId,
          query,
          asset_tag: selectedAsset?.asset_tag || null,
        }),
      })

      if (!response.body) throw new Error('No response body')

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let currentEventType = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (line.startsWith('event: ')) {
            currentEventType = line.slice(7).trim()
            continue
          }
          if (!line.startsWith('data: ')) continue

          try {
            const data = JSON.parse(line.slice(6))

            if (currentEventType === 'agent_update' && data.node) {
              setCurrentNode(data.node)
              finalAgentPath = finalAgentPath.includes(data.node) ? finalAgentPath : [...finalAgentPath, data.node]
              setAgentPath([...finalAgentPath])
            } else if (currentEventType === 'retrieval_complete' && data.chunks_found) {
              setSourceCounts(data.chunks_found)
            } else if (currentEventType === 'token' && data.text) {
              streamContent += data.text
              setMessages(prev => prev.map((m, i) =>
                i === prev.length - 1 ? { ...m, content: streamContent } : m
              ))
            } else if (currentEventType === 'citations' && data.citations) {
              msgCitations = data.citations
              setCitations(data.citations)
            } else if (currentEventType === 'eval_preview') {
              evalScores = {
                faithfulness: data.faithfulness,
                safety: data.safety_score,
                completeness: data.completeness,
              }
            } else if (currentEventType === 'done') {
              promptVersion = data.prompt_version || ''
              latencyMs = data.total_latency_ms || 0
              if (data.agent_path) finalAgentPath = data.agent_path
              setAgentPath(finalAgentPath)
              setCurrentNode('')
            }

            currentEventType = ''
          } catch { /* parse error, skip */ }
        }
      }
    } catch (e) {
      streamContent = `Error: ${e instanceof Error ? e.message : 'Unknown error'}`
    }

    // Finalize the axiom message
    setMessages(prev => prev.map((m, i) =>
      i === prev.length - 1 ? {
        ...m,
        content: streamContent || 'No response generated.',
        is_streaming: false,
        agent_path: finalAgentPath,
        citations: msgCitations,
        eval_scores: evalScores,
        prompt_version: promptVersion,
        latency_ms: latencyMs,
      } : m
    ))
    setIsStreaming(false)
  }, [input, isStreaming, sessionId, selectedAsset])

  const pieData = Object.entries(sourceCounts).map(([name, value]) => ({ name, value }))

  return (
    <div className="h-[calc(100vh-3rem)] flex flex-col">
      {/* Top bar */}
      <div className="flex items-center gap-3 px-4 py-2 border-b border-[#30363d] bg-[#161b22] flex-shrink-0">
        <select
          value={selectedAsset?.asset_tag || ''}
          onChange={e => setSelectedAsset(equipment.find(eq => eq.asset_tag === e.target.value) || null)}
          className="bg-[#0d1117] border border-[#30363d] rounded px-2 py-1 text-xs text-gray-300 focus:outline-none focus:border-orange-500"
        >
          <option value="">— Select Equipment —</option>
          {equipment.map(eq => (
            <option key={eq.asset_tag} value={eq.asset_tag}>{eq.asset_tag} — {eq.name}</option>
          ))}
        </select>
        <span className="text-xs text-gray-600 font-mono">{sessionId}</span>
        <button
          onClick={newSession}
          className="ml-auto flex items-center gap-1.5 text-xs text-gray-400 hover:text-gray-200 border border-[#30363d] rounded px-2 py-1 transition-colors"
        >
          <RefreshCw className="w-3 h-3" /> New Session
        </button>
      </div>

      {/* Main 3-column layout */}
      <div className="flex flex-1 overflow-hidden">
        {/* LEFT: Knowledge Context */}
        <div className="w-60 flex-shrink-0 border-r border-[#30363d] overflow-y-auto p-3 space-y-4">
          {selectedAsset ? (
            <div className="bg-[#0d1117] border border-[#30363d] rounded p-2.5 space-y-1.5">
              <p className="text-xs font-mono font-bold text-orange-400">{selectedAsset.asset_tag}</p>
              <p className="text-xs text-gray-300">{selectedAsset.name}</p>
              <p className="text-xs text-gray-500">{selectedAsset.manufacturer}</p>
              <div className="flex gap-1 flex-wrap">
                <CriticalityBadge criticality={selectedAsset.criticality} />
              </div>
              <StatusBadge status={selectedAsset.status} />
              <p className="text-xs text-gray-600">Last PM: {selectedAsset.last_pm_date}</p>
            </div>
          ) : (
            <div className="bg-[#0d1117] border border-dashed border-[#30363d] rounded p-3 text-xs text-gray-600 text-center">
              Select equipment above to see context
            </div>
          )}

          <div>
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-1.5">Alarm Codes</p>
            <input
              value={alarmInput}
              onChange={e => handleAlarmInput(e.target.value)}
              placeholder="Paste alarm codes..."
              className="w-full bg-[#0d1117] border border-[#30363d] rounded px-2 py-1 text-xs text-gray-300 focus:outline-none focus:border-orange-500 font-mono"
            />
            {parsedAlarms.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1">
                {parsedAlarms.map(code => (
                  <AlarmCodeBadge key={code} code={code} severity="warning" />
                ))}
              </div>
            )}
          </div>

          <div>
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-1.5">Agent Activity</p>
            <AgentStepTracker agentPath={agentPath} currentNode={currentNode} isRunning={isStreaming} />
          </div>
        </div>

        {/* CENTER: Chat */}
        <div className="flex-1 flex flex-col overflow-hidden">
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.length === 0 && (
              <div className="flex flex-col items-center justify-center h-full text-center">
                <div className="text-5xl mb-4">⬡</div>
                <p className="text-gray-400 font-semibold">AXIOM is ready</p>
                <p className="text-gray-600 text-sm mt-1">Describe a fault, paste an alarm code, or ask about a procedure</p>
                <div className="flex flex-wrap gap-2 mt-4 justify-center">
                  {SHORTCUTS.map(s => (
                    <button
                      key={s}
                      onClick={() => { setInput(s); sendMessage(s) }}
                      className="text-xs border border-[#30363d] hover:border-orange-500/50 text-gray-400 hover:text-gray-200 px-2.5 py-1 rounded transition-colors"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((msg, i) => (
              <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                {msg.role === 'user' ? (
                  <div className="max-w-[70%] bg-[#21262d] border border-[#30363d] rounded-lg px-3 py-2 text-sm text-gray-200">
                    {msg.content}
                  </div>
                ) : (
                  <div className="w-full max-w-[90%] bg-[#161b22] border border-[#30363d] rounded-lg p-4">
                    {msg.agent_path && msg.agent_path.length > 0 && (
                      <div className="flex items-center gap-1 mb-2 flex-wrap">
                        {msg.agent_path.map((node, ni) => (
                          <span key={ni} className="text-xs text-gray-600">
                            {ni > 0 && '→ '}
                            <span className="text-gray-500">{node.replace('_', ' ')}</span>
                          </span>
                        ))}
                      </div>
                    )}
                    {msg.content.includes('SAFETY CRITICAL') && (
                      <div className="bg-amber-950 border border-amber-800 rounded p-2 mb-3 text-xs text-amber-300">
                        {msg.content.split('---')[0]}
                      </div>
                    )}
                    <StreamingDiagnosis
                      content={msg.content.includes('---') ? msg.content.split('---').slice(1).join('---') : msg.content}
                      isStreaming={msg.is_streaming}
                    />
                    <div className="mt-3 flex items-center justify-between">
                      {msg.prompt_version && <PromptVersionBadge version={msg.prompt_version} />}
                      {msg.latency_ms && (
                        <span className="text-xs text-gray-600 font-mono">{msg.latency_ms}ms</span>
                      )}
                    </div>
                    {msg.eval_scores && (
                      <EvalScoreRow
                        faithfulness={msg.eval_scores.faithfulness}
                        safety={msg.eval_scores.safety}
                        completeness={msg.eval_scores.completeness}
                      />
                    )}
                    {!msg.is_streaming && (
                      <FeedbackWidget sessionId={msg.session_id} />
                    )}
                  </div>
                )}
              </div>
            ))}
            <div ref={chatBottomRef} />
          </div>

          {/* Input area */}
          <div className="border-t border-[#30363d] p-3 flex-shrink-0">
            <div className="flex gap-2 mb-2">
              {SHORTCUTS.map(s => (
                <button
                  key={s}
                  onClick={() => setInput(s)}
                  className="text-xs text-gray-500 hover:text-gray-300 border border-[#30363d] hover:border-orange-500/30 px-2 py-0.5 rounded transition-colors"
                >
                  {s}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <textarea
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage() } }}
                placeholder="Describe the fault, paste an alarm code, or ask a procedure question..."
                rows={2}
                disabled={isStreaming}
                className="flex-1 bg-[#0d1117] border border-[#30363d] rounded px-3 py-2 text-sm text-gray-200 resize-none focus:outline-none focus:border-orange-500 transition-colors disabled:opacity-50"
              />
              <button
                onClick={() => sendMessage()}
                disabled={!input.trim() || isStreaming}
                className="flex items-center gap-1.5 bg-orange-600 hover:bg-orange-500 disabled:opacity-40 text-white px-3 rounded text-sm font-medium transition-colors"
              >
                {isStreaming ? <Zap className="w-4 h-4 animate-pulse" /> : <Send className="w-4 h-4" />}
              </button>
            </div>
          </div>
        </div>

        {/* RIGHT: Sources Panel */}
        <div className="w-64 flex-shrink-0 border-l border-[#30363d] overflow-y-auto p-3 space-y-4">
          <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide">Knowledge Sources Used</p>
          {citations.length === 0 && !isStreaming && (
            <p className="text-xs text-gray-600">Sources will appear after diagnosis.</p>
          )}
          {citations.length > 0 && (
            <>
              <div className="space-y-2">
                {citations.map((c, i) => (
                  <SourceCitation key={i} citation={c} />
                ))}
              </div>
              {pieData.length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-1">Retrieval Mix</p>
                  <ResponsiveContainer width="100%" height={120}>
                    <PieChart>
                      <Pie data={pieData} dataKey="value" cx="50%" cy="50%" outerRadius={45} label={({ name, value }) => `${name}:${value}`} labelLine={false} fontSize={9}>
                        {pieData.map((entry) => (
                          <Cell key={entry.name} fill={PIE_COLORS[entry.name as keyof typeof PIE_COLORS] || '#6b7280'} />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={{ background: '#161b22', border: '1px solid #30363d', fontSize: 10 }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
