import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import axios from 'axios'
import { Search, BookOpen, Clipboard, Wrench } from 'lucide-react'

const SOURCE_ICONS = { manual: BookOpen, sop: Clipboard, resolution: Wrench }
const SOURCE_COLORS = { manual: 'text-blue-400', sop: 'text-purple-400', resolution: 'text-green-400' }

export function KnowledgePage() {
  const [query, setQuery] = useState('')
  const [sources, setSources] = useState({ manuals: true, sops: true, resolutions: true })
  const [results, setResults] = useState<Record<string, unknown>[]>([])
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  const search = async () => {
    if (!query.trim()) return
    setLoading(true)
    const src = Object.entries(sources).filter(([, v]) => v).map(([k]) => k).join(',')
    try {
      const res = await axios.get('/api/knowledge/search', { params: { q: query, sources: src } })
      setResults(res.data)
    } catch {
      setResults([])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-screen-xl mx-auto px-4 py-6">
      <h1 className="text-xl font-bold text-gray-100 mb-1">Knowledge Explorer</h1>
      <p className="text-sm text-gray-500 mb-6">Search across all manuals, SOPs, and historical resolutions</p>
      <div className="flex gap-3 mb-4">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500" />
          <input
            value={query}
            onChange={e => setQuery(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && search()}
            placeholder="Search industrial knowledge base..."
            className="w-full bg-[#161b22] border border-[#30363d] rounded pl-10 pr-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-orange-500"
          />
        </div>
        <button onClick={search} disabled={loading}
          className="bg-orange-600 hover:bg-orange-500 text-white px-4 py-2 rounded text-sm font-medium transition-colors disabled:opacity-50">
          {loading ? 'Searching...' : 'Search'}
        </button>
      </div>
      <div className="flex gap-4 mb-6">
        {(Object.entries(sources) as [string, boolean][]).map(([src, val]) => (
          <label key={src} className="flex items-center gap-2 cursor-pointer text-sm text-gray-400">
            <input type="checkbox" checked={val} onChange={e => setSources(s => ({ ...s, [src]: e.target.checked }))}
              className="accent-orange-500" />
            {src.charAt(0).toUpperCase() + src.slice(1)}
          </label>
        ))}
      </div>
      {results.length > 0 && (
        <div className="space-y-3">
          {results.map((r, i) => {
            const srcType = r.source_type as keyof typeof SOURCE_ICONS
            const Icon = SOURCE_ICONS[srcType] || BookOpen
            const color = SOURCE_COLORS[srcType] || 'text-gray-400'
            return (
              <div key={i} className="bg-[#161b22] border border-[#30363d] rounded-lg p-4 hover:border-orange-500/30 transition-colors">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <Icon className={`w-4 h-4 ${color} flex-shrink-0`} />
                    <p className="text-sm font-medium text-gray-200">{r.title as string}</p>
                    <span className={`text-xs uppercase tracking-wide ${color}`}>{r.source_type as string}</span>
                  </div>
                  <div className="flex items-center gap-2 flex-shrink-0">
                    <div className="flex items-center gap-1">
                      <div className="w-16 bg-gray-800 rounded-full h-1.5">
                        <div className={`h-1.5 rounded-full ${color.replace('text-', 'bg-')}`}
                          style={{ width: `${Math.round((r.relevance_score as number) * 100)}%` }} />
                      </div>
                      <span className="text-xs text-gray-500 font-mono">{Math.round((r.relevance_score as number) * 100)}%</span>
                    </div>
                    <button
                      onClick={() => navigate(`/diagnose?context=${encodeURIComponent(r.title as string)}`)}
                      className="text-xs bg-orange-600/20 border border-orange-600/30 text-orange-400 hover:bg-orange-600/30 px-2 py-0.5 rounded transition-colors"
                    >
                      Use in Diagnosis
                    </button>
                  </div>
                </div>
                <p className="text-xs text-gray-500 mt-2 leading-relaxed line-clamp-3">{r.content as string}</p>
              </div>
            )
          })}
        </div>
      )}
      {results.length === 0 && query && !loading && (
        <p className="text-gray-500 text-sm text-center py-12">No results found. Try different keywords.</p>
      )}
    </div>
  )
}
