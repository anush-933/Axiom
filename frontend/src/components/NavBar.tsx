import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Activity, Terminal, Cpu, Search, BarChart2, FileText, LogOut } from 'lucide-react'
import clsx from 'clsx'

const NAV_ITEMS = [
  { path: '/dashboard', label: 'Dashboard', icon: Activity },
  { path: '/diagnose', label: 'Diagnose', icon: Terminal },
  { path: '/equipment', label: 'Equipment', icon: Cpu },
  { path: '/knowledge', label: 'Knowledge', icon: Search },
  { path: '/eval', label: 'Eval Observatory', icon: BarChart2 },
  { path: '/reports', label: 'Reports', icon: FileText },
]

export function NavBar() {
  const location = useLocation()
  const navigate = useNavigate()

  const logout = () => {
    localStorage.clear()
    navigate('/login')
  }

  return (
    <nav className="border-b border-[#30363d] bg-[#161b22] sticky top-0 z-50">
      <div className="max-w-screen-2xl mx-auto px-4 flex items-center gap-6 h-12">
        <Link to="/dashboard" className="flex items-center gap-2 font-mono font-bold text-orange-400 text-sm tracking-wider flex-shrink-0">
          <span className="text-lg">⬡</span>
          AXIOM
        </Link>
        <div className="flex items-center gap-1 flex-1">
          {NAV_ITEMS.map(({ path, label, icon: Icon }) => (
            <Link
              key={path}
              to={path}
              className={clsx(
                'flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-medium transition-colors',
                location.pathname === path || location.pathname.startsWith(path + '/')
                  ? 'bg-orange-500/10 text-orange-400'
                  : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800'
              )}
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
            </Link>
          ))}
        </div>
        <button onClick={logout} className="flex items-center gap-1.5 text-xs text-gray-500 hover:text-gray-300 transition-colors">
          <LogOut className="w-3.5 h-3.5" />
          Logout
        </button>
      </div>
    </nav>
  )
}
