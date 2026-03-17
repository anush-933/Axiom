import { useState, useEffect } from 'react'
import axios from 'axios'

interface AuthState {
  token: string | null
  role: string | null
  email: string | null
}

export function useAuth() {
  const [auth, setAuth] = useState<AuthState>({
    token: localStorage.getItem('axiom_token'),
    role: localStorage.getItem('axiom_role'),
    email: localStorage.getItem('axiom_email'),
  })

  const login = async (email: string, password: string) => {
    const res = await axios.post('/api/auth/login', { email, password })
    const { access_token, user_role } = res.data
    localStorage.setItem('axiom_token', access_token)
    localStorage.setItem('axiom_role', user_role)
    localStorage.setItem('axiom_email', email)
    axios.defaults.headers.common['Authorization'] = `Bearer ${access_token}`
    setAuth({ token: access_token, role: user_role, email })
    return res.data
  }

  const logout = () => {
    localStorage.removeItem('axiom_token')
    localStorage.removeItem('axiom_role')
    localStorage.removeItem('axiom_email')
    delete axios.defaults.headers.common['Authorization']
    setAuth({ token: null, role: null, email: null })
  }

  useEffect(() => {
    if (auth.token) {
      axios.defaults.headers.common['Authorization'] = `Bearer ${auth.token}`
    }
  }, [auth.token])

  return { ...auth, login, logout, isAuthenticated: !!auth.token }
}
