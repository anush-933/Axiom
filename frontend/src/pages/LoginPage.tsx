import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import axios from 'axios'

export function LoginPage() {
  const [email, setEmail] = useState('tech_l1@axiom.com')
  const [password, setPassword] = useState('axiom2024')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const res = await axios.post('/api/auth/login', { email, password })
      localStorage.setItem('axiom_token', res.data.access_token)
      localStorage.setItem('axiom_role', res.data.user_role)
      localStorage.setItem('axiom_email', email)
      axios.defaults.headers.common['Authorization'] = `Bearer ${res.data.access_token}`
      navigate('/dashboard')
    } catch {
      setError('Invalid credentials. Use tech_l1@axiom.com / axiom2024')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#0d1117] flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <div className="text-6xl mb-4">⬡</div>
          <h1 className="text-2xl font-bold text-orange-400 font-mono tracking-wider">AXIOM</h1>
          <p className="text-gray-500 text-sm mt-1">Industrial Knowledge Orchestration System</p>
        </div>
        <div className="bg-[#161b22] border border-[#30363d] rounded-lg p-6">
          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs text-gray-400 mb-1 font-medium">EMAIL</label>
              <input
                type="email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                className="w-full bg-[#0d1117] border border-[#30363d] rounded px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-orange-500 transition-colors"
              />
            </div>
            <div>
              <label className="block text-xs text-gray-400 mb-1 font-medium">PASSWORD</label>
              <input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                className="w-full bg-[#0d1117] border border-[#30363d] rounded px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-orange-500 transition-colors"
              />
            </div>
            {error && <p className="text-red-400 text-xs">{error}</p>}
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-orange-600 hover:bg-orange-500 text-white font-semibold py-2 rounded transition-colors disabled:opacity-50 text-sm"
            >
              {loading ? 'Signing in...' : 'Sign In'}
            </button>
          </form>
          <div className="mt-4 pt-4 border-t border-[#30363d]">
            <p className="text-xs text-gray-500 font-mono">Demo accounts:</p>
            {[
              ['tech_l1@axiom.com', 'technician_l1'],
              ['tech_l2@axiom.com', 'technician_l2'],
              ['engineer@axiom.com', 'engineer'],
            ].map(([e, r]) => (
              <button
                key={e}
                onClick={() => { setEmail(e); setPassword('axiom2024') }}
                className="block w-full text-left text-xs text-gray-500 hover:text-gray-300 py-0.5 font-mono transition-colors"
              >
                {e} <span className="text-gray-600">— {r}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
