import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import axios from 'axios'
import { Search } from 'lucide-react'
import { CriticalityBadge } from '../components/CriticalityBadge'
import { StatusBadge } from '../components/StatusBadge'
import { Equipment } from '../types'

export function EquipmentPage() {
  const [equipment, setEquipment] = useState<Equipment[]>([])
  const [search, setSearch] = useState('')
  const [filterStatus, setFilterStatus] = useState('')
  const [filterCriticality, setFilterCriticality] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    axios.get('/api/equipment').then(r => setEquipment(r.data)).catch(() => {})
  }, [])

  const filtered = equipment.filter(eq => {
    const matchSearch = !search || eq.asset_tag.toLowerCase().includes(search.toLowerCase()) || eq.name.toLowerCase().includes(search.toLowerCase())
    const matchStatus = !filterStatus || eq.status === filterStatus
    const matchCrit = !filterCriticality || eq.criticality === filterCriticality
    return matchSearch && matchStatus && matchCrit
  })

  return (
    <div className="max-w-screen-2xl mx-auto px-4 py-6">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-gray-100">Equipment Intelligence</h1>
        <span className="text-sm text-gray-500">{filtered.length} of {equipment.length} assets</span>
      </div>
      <div className="flex gap-3 mb-6">
        <div className="relative">
          <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-500" />
          <input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search equipment..."
            className="bg-[#161b22] border border-[#30363d] rounded pl-8 pr-3 py-1.5 text-sm text-gray-300 focus:outline-none focus:border-orange-500 w-64" />
        </div>
        <select value={filterStatus} onChange={e => setFilterStatus(e.target.value)}
          className="bg-[#161b22] border border-[#30363d] rounded px-2 py-1.5 text-sm text-gray-300 focus:outline-none focus:border-orange-500">
          <option value="">All Status</option>
          <option value="operational">Operational</option>
          <option value="degraded">Degraded</option>
          <option value="under_maintenance">Under Maintenance</option>
          <option value="offline">Offline</option>
        </select>
        <select value={filterCriticality} onChange={e => setFilterCriticality(e.target.value)}
          className="bg-[#161b22] border border-[#30363d] rounded px-2 py-1.5 text-sm text-gray-300 focus:outline-none focus:border-orange-500">
          <option value="">All Criticality</option>
          <option value="critical">Critical</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
      </div>
      <div className="grid grid-cols-4 gap-4">
        {filtered.map(eq => (
          <div key={eq.asset_tag} onClick={() => navigate(`/equipment/${eq.asset_tag}`)}
            className="bg-[#161b22] border border-[#30363d] rounded-lg p-4 cursor-pointer hover:border-orange-500/50 transition-colors">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-mono font-bold text-orange-400">{eq.asset_tag}</span>
              <CriticalityBadge criticality={eq.criticality} />
            </div>
            <p className="text-sm text-gray-200 font-medium mb-0.5">{eq.name}</p>
            <p className="text-xs text-gray-500 mb-1">{eq.manufacturer} — {eq.model_number}</p>
            <p className="text-xs text-gray-600 mb-2">{eq.location}</p>
            <StatusBadge status={eq.status} />
            <p className="text-xs text-gray-600 mt-2">Last PM: {eq.last_pm_date}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
