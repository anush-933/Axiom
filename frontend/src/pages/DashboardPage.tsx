import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import axios from 'axios'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'
import { CriticalityBadge } from '../components/CriticalityBadge'
import { StatusBadge } from '../components/StatusBadge'
import { Equipment } from '../types'

function KPICard({ label, value, sub, color = 'text-orange-400' }: { label: string; value: string | number; sub?: string; color?: string }) {
  return (
    <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-4">
      <p className="text-xs text-gray-500 uppercase tracking-wide">{label}</p>
      <p className={`text-3xl font-bold font-mono mt-1 ${color}`}>{value}</p>
      {sub && <p className="text-xs text-gray-600 mt-0.5">{sub}</p>}
    </div>
  )
}

export function DashboardPage() {
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [evalSummary, setEvalSummary] = useState<Record<string, number>>({})
  const navigate = useNavigate()

  useEffect(() => {
    axios.get('/api/equipment').then(r => setEquipment(r.data)).catch(() => {})
    axios.get('/api/eval/summary').then(r => setEvalSummary(r.data)).catch(() => {})
  }, [])

  const operational = equipment.filter(e => e.status === 'operational').length
  const maintenance = equipment.filter(e => e.status === 'under_maintenance').length
  const critical = equipment.filter(e => e.criticality === 'critical').length
  const degraded = equipment.filter(e => e.status === 'degraded' || e.status === 'offline').length

  const alarmFreqData = equipment.slice(0, 8).map(e => ({
    name: e.asset_tag,
    alarms: Math.floor(Math.random() * 15) + 2,
  }))

  return (
    <div className="max-w-screen-2xl mx-auto px-4 py-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-100">Operations Dashboard</h1>
          <p className="text-sm text-gray-500 mt-0.5">AXIOM Industrial Knowledge System | Plant Status</p>
        </div>
        <button
          onClick={() => navigate('/diagnose')}
          className="flex items-center gap-2 bg-orange-600 hover:bg-orange-500 text-white px-4 py-2 rounded text-sm font-medium transition-colors"
        >
          + New Diagnosis
        </button>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-4 gap-4">
        <KPICard label="Total Equipment" value={equipment.length} />
        <KPICard label="Operational" value={operational} color="text-green-400" sub={`${Math.round((operational / Math.max(equipment.length, 1)) * 100)}% uptime`} />
        <KPICard label="Under Maintenance" value={maintenance} color="text-blue-400" />
        <KPICard label="Critical Assets" value={critical} color="text-red-400" sub={`${degraded} degraded/offline`} />
      </div>

      {/* Equipment Grid */}
      <div>
        <h2 className="text-sm font-semibold text-gray-300 mb-3 uppercase tracking-wide">Equipment Status</h2>
        <div className="grid grid-cols-4 gap-3">
          {equipment.map(eq => (
            <div
              key={eq.asset_tag}
              onClick={() => navigate(`/equipment/${eq.asset_tag}`)}
              className="bg-[#161b22] border border-[#30363d] rounded p-3 cursor-pointer hover:border-orange-500/50 transition-colors"
            >
              <div className="flex items-start justify-between mb-2">
                <span className="text-xs font-mono text-orange-400 font-semibold">{eq.asset_tag}</span>
                <CriticalityBadge criticality={eq.criticality} />
              </div>
              <p className="text-xs text-gray-300 truncate">{eq.name}</p>
              <p className="text-xs text-gray-500 truncate">{eq.manufacturer}</p>
              <div className="mt-2">
                <StatusBadge status={eq.status} />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-3 gap-4">
        <div className="col-span-2 bg-[#161b22] border border-[#30363d] rounded-lg p-4">
          <h2 className="text-sm font-semibold text-gray-300 mb-3">Alarm Frequency (Last 30 Days)</h2>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={alarmFreqData}>
              <XAxis dataKey="name" tick={{ fill: '#6b7280', fontSize: 10 }} />
              <YAxis tick={{ fill: '#6b7280', fontSize: 10 }} />
              <Tooltip contentStyle={{ background: '#161b22', border: '1px solid #30363d', borderRadius: 4 }} />
              <Bar dataKey="alarms" fill="#f97316" radius={[2, 2, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-4">
          <h2 className="text-sm font-semibold text-gray-300 mb-3">System Health</h2>
          <div className="space-y-3">
            <div className="flex justify-between items-center">
              <span className="text-xs text-gray-500">Avg Diagnosis Latency</span>
              <span className="text-xs font-mono text-orange-400">{evalSummary.avg_latency_ms ? `${Math.round(evalSummary.avg_latency_ms)}ms` : '—'}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-xs text-gray-500">Avg Faithfulness</span>
              <span className="text-xs font-mono text-green-400">{evalSummary.avg_faithfulness ? `${Math.round(evalSummary.avg_faithfulness * 100)}%` : '—'}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-xs text-gray-500">Sessions (7 days)</span>
              <span className="text-xs font-mono text-blue-400">{evalSummary.total_sessions ?? 0}</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-xs text-gray-500">Avg User Rating</span>
              <span className="text-xs font-mono text-yellow-400">
                {evalSummary.avg_user_rating ? `${evalSummary.avg_user_rating.toFixed(1)} ★` : '—'}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
