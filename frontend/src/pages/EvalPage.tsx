import { useEffect, useState } from 'react'
import axios from 'axios'
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { TrendingUp, TrendingDown } from 'lucide-react'
import { PromptPerformance } from '../types'

function MetricCard({ label, value, unit = '', trend, color = 'text-orange-400' }: {
  label: string; value: number | null; unit?: string; trend?: number; color?: string
}) {
  const displayVal = value !== null && value !== undefined
    ? (unit === '%' ? `${Math.round(value * 100)}%` : unit === 'ms' ? `${Math.round(value)}ms` : `${value.toFixed(1)}${unit}`)
    : '—'
  return (
    <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-4">
      <p className="text-xs text-gray-500 uppercase tracking-wide">{label}</p>
      <div className="flex items-end gap-2 mt-1">
        <p className={`text-2xl font-bold font-mono ${color}`}>{displayVal}</p>
        {trend !== undefined && trend !== 0 && (
          <span className={`text-xs mb-1 flex items-center gap-0.5 ${trend > 0 ? 'text-green-400' : 'text-red-400'}`}>
            {trend > 0 ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
            {Math.abs(trend).toFixed(1)}%
          </span>
        )}
      </div>
    </div>
  )
}

export function EvalPage() {
  const [summary, setSummary] = useState<Record<string, number>>({})
  const [trends, setTrends] = useState<Record<string, unknown>[]>([])
  const [promptPerf, setPromptPerf] = useState<PromptPerformance[]>([])
  const [evalLogs, setEvalLogs] = useState<{ items: Record<string, unknown>[]; total: number }>({ items: [], total: 0 })

  useEffect(() => {
    axios.get('/api/eval/summary').then(r => setSummary(r.data)).catch(() => {})
    axios.get('/api/eval/trends').then(r => setTrends(r.data)).catch(() => {})
    axios.get('/api/eval/prompt-performance').then(r => setPromptPerf(r.data)).catch(() => {})
    axios.get('/api/eval/logs').then(r => setEvalLogs(r.data)).catch(() => {})
  }, [])

  return (
    <div className="max-w-screen-2xl mx-auto px-4 py-6 space-y-8">
      <div>
        <h1 className="text-xl font-bold text-gray-100">Eval Observatory</h1>
        <p className="text-sm text-gray-500 mt-0.5">AXIOM Evaluation & Prompt Observatory — 7-day rolling metrics</p>
      </div>

      {/* System Health */}
      <div className="grid grid-cols-5 gap-4">
        <MetricCard label="Avg Faithfulness" value={summary.avg_faithfulness ?? null} unit="%" color="text-green-400" />
        <MetricCard label="Avg Safety Score" value={summary.avg_safety_score ?? null} unit="%" color="text-green-400" />
        <MetricCard label="Avg Completeness" value={summary.avg_completeness ?? null} unit="%" color="text-blue-400" />
        <MetricCard label="Avg Latency" value={summary.avg_latency_ms ?? null} unit="ms" color="text-yellow-400" />
        <MetricCard label="Avg User Rating" value={summary.avg_user_rating ?? null} unit=" ★" color="text-orange-400" />
      </div>

      {/* Score Trends */}
      {trends.length > 0 && (
        <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-4">
          <h2 className="text-sm font-semibold text-gray-300 mb-4">Score Trends (30 days)</h2>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={trends}>
              <CartesianGrid strokeDasharray="3 3" stroke="#21262d" />
              <XAxis dataKey="date" tick={{ fill: '#6b7280', fontSize: 10 }} />
              <YAxis domain={[0, 1]} tick={{ fill: '#6b7280', fontSize: 10 }} />
              <Tooltip contentStyle={{ background: '#161b22', border: '1px solid #30363d' }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="faithfulness" stroke="#22c55e" strokeWidth={2} dot={false} name="Faithfulness" />
              <Line type="monotone" dataKey="safety" stroke="#3b82f6" strokeWidth={2} dot={false} name="Safety" />
              <Line type="monotone" dataKey="completeness" stroke="#f97316" strokeWidth={2} dot={false} name="Completeness" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Prompt Performance */}
      <div className="bg-[#161b22] border border-[#30363d] rounded-lg overflow-hidden">
        <div className="p-4 border-b border-[#30363d]">
          <h2 className="text-sm font-semibold text-gray-300">Prompt Performance</h2>
          <p className="text-xs text-gray-500 mt-0.5">Per-version metrics — version control for prompts as code</p>
        </div>
        <table className="w-full text-xs">
          <thead className="bg-[#21262d]">
            <tr>
              {['Prompt', 'Version', 'Faithfulness', 'Avg Rating', 'Latency', 'Samples', 'Status'].map(h => (
                <th key={h} className="px-4 py-2 text-left text-gray-400 uppercase tracking-wide">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {promptPerf.map((p, i) => (
              <tr key={i} className={`border-t border-[#21262d] ${p.is_active ? 'bg-orange-500/5' : ''}`}>
                <td className="px-4 py-2 text-gray-300 font-mono">{p.prompt_name}</td>
                <td className="px-4 py-2 text-gray-400 font-mono">v{p.version}</td>
                <td className="px-4 py-2 text-green-400 font-mono">{Math.round(p.avg_faithfulness * 100)}%</td>
                <td className="px-4 py-2 text-yellow-400 font-mono">{p.avg_rating ? p.avg_rating.toFixed(1) + ' ★' : '—'}</td>
                <td className="px-4 py-2 text-gray-400 font-mono">{Math.round(p.avg_latency_ms)}ms</td>
                <td className="px-4 py-2 text-gray-500">{p.sample_count}</td>
                <td className="px-4 py-2">
                  <span className={`px-1.5 py-0.5 rounded text-xs font-semibold ${p.is_active ? 'bg-green-900 text-green-400' : 'bg-gray-800 text-gray-500'}`}>
                    {p.is_active ? 'ACTIVE' : 'DEPRECATED'}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Eval Log */}
      <div className="bg-[#161b22] border border-[#30363d] rounded-lg overflow-hidden">
        <div className="p-4 border-b border-[#30363d]">
          <h2 className="text-sm font-semibold text-gray-300">Evaluation Log</h2>
          <span className="text-xs text-gray-500">{evalLogs.total} total entries</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-[#21262d]">
              <tr>
                {['Time', 'Intent', 'Asset', 'Faithful', 'Safety', 'Complete', 'Latency', 'Prompt', 'Rating', 'Helpful'].map(h => (
                  <th key={h} className="px-3 py-2 text-left text-gray-400 uppercase tracking-wide whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {evalLogs.items.map((log: Record<string, unknown>, i: number) => (
                <tr key={i} className="border-t border-[#21262d] hover:bg-[#21262d]">
                  <td className="px-3 py-1.5 text-gray-500 font-mono whitespace-nowrap">{(log.timestamp as string)?.slice(0, 16)}</td>
                  <td className="px-3 py-1.5 text-gray-400">{log.intent_classified as string}</td>
                  <td className="px-3 py-1.5 text-orange-400 font-mono">{(log.asset_tag as string) || '—'}</td>
                  <td className="px-3 py-1.5 text-green-400 font-mono">{log.faithfulness_score ? `${Math.round((log.faithfulness_score as number) * 100)}%` : '—'}</td>
                  <td className="px-3 py-1.5 text-blue-400 font-mono">{log.safety_score ? `${Math.round((log.safety_score as number) * 100)}%` : '—'}</td>
                  <td className="px-3 py-1.5 text-purple-400 font-mono">{log.answer_completeness ? `${Math.round((log.answer_completeness as number) * 100)}%` : '—'}</td>
                  <td className="px-3 py-1.5 text-gray-400 font-mono">{log.latency_ms as string}ms</td>
                  <td className="px-3 py-1.5 text-gray-500 font-mono">{log.prompt_version as string}</td>
                  <td className="px-3 py-1.5 text-yellow-400">{log.technician_feedback ? '★'.repeat(log.technician_feedback as number) : '—'}</td>
                  <td className="px-3 py-1.5">{log.was_helpful === true ? <span className="text-green-500">✓</span> : log.was_helpful === false ? <span className="text-red-500">✗</span> : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
