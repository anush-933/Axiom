import { useEffect, useState } from 'react'
import axios from 'axios'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { FileText, Download } from 'lucide-react'

export function ReportsPage() {
  const [sessions, setSessions] = useState<Record<string, unknown>[]>([])
  const [reports, setReports] = useState<Record<string, unknown>[]>([])
  const [selectedSession, setSelectedSession] = useState('')
  const [activeReport, setActiveReport] = useState<Record<string, unknown> | null>(null)
  const [generating, setGenerating] = useState(false)

  useEffect(() => {
    axios.get('/api/diagnose/sessions').then(r => setSessions(r.data)).catch(() => {})
    axios.get('/api/reports').then(r => setReports(r.data)).catch(() => {})
  }, [])

  const generateReport = async () => {
    if (!selectedSession) return
    setGenerating(true)
    try {
      const res = await axios.post('/api/reports/rca', { session_id: selectedSession })
      setActiveReport(res.data)
      setReports(prev => [res.data, ...prev])
    } catch (e) {
      console.error('Report generation failed', e)
    } finally {
      setGenerating(false)
    }
  }

  const downloadReport = () => {
    if (!activeReport) return
    const blob = new Blob([activeReport.content as string], { type: 'text/markdown' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${activeReport.title}.md`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="max-w-screen-2xl mx-auto px-4 py-6">
      <h1 className="text-xl font-bold text-gray-100 mb-1">RCA Reports</h1>
      <p className="text-sm text-gray-500 mb-6">Generate formal Root Cause Analysis reports from diagnosis sessions</p>

      <div className="grid grid-cols-3 gap-6">
        <div className="space-y-4">
          <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-4">
            <h2 className="text-sm font-semibold text-gray-300 mb-3">Generate New Report</h2>
            <select
              value={selectedSession}
              onChange={e => setSelectedSession(e.target.value)}
              className="w-full bg-[#0d1117] border border-[#30363d] rounded px-2 py-1.5 text-xs text-gray-300 focus:outline-none focus:border-orange-500 mb-3"
            >
              <option value="">— Select Session —</option>
              {sessions.map((s: Record<string, unknown>) => (
                <option key={s.session_id as string} value={s.session_id as string}>
                  {(s.session_id as string).slice(0, 20)}... — {s.asset_tag as string || 'General'}
                </option>
              ))}
            </select>
            <button
              onClick={generateReport}
              disabled={!selectedSession || generating}
              className="w-full bg-orange-600 hover:bg-orange-500 disabled:opacity-40 text-white py-2 rounded text-sm font-medium transition-colors"
            >
              {generating ? 'Generating...' : '+ Generate RCA Report'}
            </button>
          </div>

          <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-4">
            <h2 className="text-sm font-semibold text-gray-300 mb-3">Report History</h2>
            <div className="space-y-2">
              {reports.map((r: Record<string, unknown>) => (
                <button
                  key={r.id as number}
                  onClick={() => setActiveReport(r)}
                  className="w-full text-left p-2 rounded hover:bg-[#21262d] transition-colors"
                >
                  <div className="flex items-center gap-2">
                    <FileText className="w-3.5 h-3.5 text-orange-400 flex-shrink-0" />
                    <div className="min-w-0">
                      <p className="text-xs text-gray-300 truncate">{r.title as string}</p>
                      <p className="text-xs text-gray-600">{(r.created_at as string)?.slice(0, 10)}</p>
                    </div>
                  </div>
                </button>
              ))}
              {reports.length === 0 && <p className="text-xs text-gray-600">No reports yet.</p>}
            </div>
          </div>
        </div>

        <div className="col-span-2">
          {activeReport ? (
            <div className="bg-[#161b22] border border-[#30363d] rounded-lg overflow-hidden">
              <div className="flex items-center justify-between px-4 py-3 border-b border-[#30363d]">
                <h2 className="text-sm font-semibold text-gray-300">{activeReport.title as string}</h2>
                <button
                  onClick={downloadReport}
                  className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-gray-200 border border-[#30363d] rounded px-2 py-1 transition-colors"
                >
                  <Download className="w-3 h-3" /> Download .md
                </button>
              </div>
              <div className="p-6 overflow-y-auto max-h-[70vh] axiom-markdown text-sm text-gray-300">
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{activeReport.content as string}</ReactMarkdown>
              </div>
            </div>
          ) : (
            <div className="bg-[#161b22] border border-dashed border-[#30363d] rounded-lg flex items-center justify-center h-64 text-gray-600 text-sm">
              Select a session and generate a report, or click a report from history
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
