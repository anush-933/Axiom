import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import axios from 'axios'
import { CriticalityBadge } from '../components/CriticalityBadge'
import { StatusBadge } from '../components/StatusBadge'
import { AlarmCodeBadge } from '../components/AlarmCodeBadge'

export function EquipmentDetailPage() {
  const { assetTag } = useParams<{ assetTag: string }>()
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null)
  const [logs, setLogs] = useState<Record<string, unknown>[]>([])
  const [activeTab, setActiveTab] = useState('overview')
  const navigate = useNavigate()

  useEffect(() => {
    if (!assetTag) return
    axios.get(`/api/equipment/${assetTag}`).then(r => setDetail(r.data)).catch(() => {})
    axios.get(`/api/logs/${assetTag}?page_size=50`).then(r => setLogs(r.data.items || [])).catch(() => {})
  }, [assetTag])

  if (!detail) return <div className="p-8 text-gray-500">Loading...</div>

  const tabs = ['overview', 'maintenance', 'alarms', 'knowledge']

  return (
    <div className="max-w-screen-xl mx-auto px-4 py-6">
      <button onClick={() => navigate('/equipment')} className="text-xs text-gray-500 hover:text-gray-300 mb-4">← Back to Equipment</button>
      <div className="flex items-start justify-between mb-6">
        <div>
          <h1 className="text-xl font-bold text-gray-100">{detail.name as string}</h1>
          <p className="text-sm text-gray-500 font-mono mt-0.5">{detail.asset_tag as string} | {detail.manufacturer as string} {detail.model_number as string}</p>
          <p className="text-xs text-gray-600 mt-0.5">{detail.location as string}</p>
        </div>
        <div className="flex gap-2 items-center">
          <CriticalityBadge criticality={detail.criticality as string} />
          <StatusBadge status={detail.status as string} />
        </div>
      </div>
      <div className="flex gap-1 mb-4 border-b border-[#30363d]">
        {tabs.map(tab => (
          <button key={tab} onClick={() => setActiveTab(tab)}
            className={`px-4 py-2 text-xs font-medium capitalize transition-colors ${activeTab === tab ? 'text-orange-400 border-b-2 border-orange-400' : 'text-gray-500 hover:text-gray-300'}`}>
            {tab}
          </button>
        ))}
      </div>
      {activeTab === 'overview' && (
        <div className="grid grid-cols-2 gap-4">
          <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-4 space-y-2">
            {[
              ['Asset Tag', detail.asset_tag as string],
              ['Manufacturer', detail.manufacturer as string],
              ['Model', detail.model_number as string],
              ['Location', detail.location as string],
              ['Installed', detail.install_date as string],
              ['Last PM', detail.last_pm_date as string],
            ].map(([label, value]) => (
              <div key={label} className="flex justify-between text-sm">
                <span className="text-gray-500">{label}</span>
                <span className="text-gray-200 font-mono text-xs">{value}</span>
              </div>
            ))}
          </div>
          <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-4">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-wide mb-2">Recent Alarms</p>
            <div className="space-y-1">
              {((detail.recent_alarms as Record<string, string>[]) || []).map((a: Record<string, string>, i: number) => (
                <div key={i} className="flex items-center gap-2">
                  <AlarmCodeBadge code={a.code} severity={a.severity as 'critical' | 'warning' | 'info'} />
                  <span className="text-xs text-gray-400 truncate">{a.description}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
      {activeTab === 'maintenance' && (
        <div className="bg-[#161b22] border border-[#30363d] rounded-lg overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-[#21262d]">
              <tr>
                {['Date', 'Tech', 'Level', 'Fault', 'Root Cause', 'Time (h)', 'Rating'].map(h => (
                  <th key={h} className="px-3 py-2 text-left text-gray-400 uppercase tracking-wide">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {logs.map((log: Record<string, unknown>, i: number) => (
                <tr key={i} className="border-t border-[#21262d] hover:bg-[#21262d] transition-colors">
                  <td className="px-3 py-2 text-gray-400 font-mono">{log.log_date as string}</td>
                  <td className="px-3 py-2 text-gray-300">{log.technician_name as string}</td>
                  <td className="px-3 py-2 text-gray-500">{log.technician_level as string}</td>
                  <td className="px-3 py-2 text-gray-300 max-w-xs truncate">{log.fault_description as string}</td>
                  <td className="px-3 py-2 text-gray-400 max-w-xs truncate">{log.root_cause_identified as string}</td>
                  <td className="px-3 py-2 text-gray-400 font-mono">{log.resolution_time_hours as string}</td>
                  <td className="px-3 py-2 text-yellow-400">{log.resolution_rating ? '★'.repeat(log.resolution_rating as number) : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {activeTab === 'alarms' && (
        <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-4">
          <p className="text-sm text-gray-400">Alarm codes for this equipment type. Use the Diagnostic Console to query specific alarms.</p>
        </div>
      )}
      {activeTab === 'knowledge' && (
        <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-4">
          <p className="text-sm text-gray-400">Use the <button className="text-orange-400 underline" onClick={() => navigate('/knowledge')}>Knowledge Explorer</button> to search manuals and SOPs for this equipment.</p>
        </div>
      )}
    </div>
  )
}
