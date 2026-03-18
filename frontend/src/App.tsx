import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useEffect } from 'react'
import axios from 'axios'
import { LoginPage } from './pages/LoginPage'
import { DashboardPage } from './pages/DashboardPage'
import { DiagnosePage } from './pages/DiagnosePage'
import { EquipmentPage } from './pages/EquipmentPage'
import { EquipmentDetailPage } from './pages/EquipmentDetailPage'
import { KnowledgePage } from './pages/KnowledgePage'
import { EvalPage } from './pages/EvalPage'
import { ReportsPage } from './pages/ReportsPage'
import { NavBar } from './components/NavBar'

function ProtectedLayout({ children }: { children: React.ReactNode }) {
  const token = localStorage.getItem('axiom_token')
  if (!token) return <Navigate to="/login" replace />
  return (
    <div className="min-h-screen bg-[#0d1117]">
      <NavBar />
      <main>{children}</main>
    </div>
  )
}

export default function App() {
  useEffect(() => {
    const token = localStorage.getItem('axiom_token')
    if (token) axios.defaults.headers.common['Authorization'] = `Bearer ${token}`
  }, [])

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/dashboard" element={<ProtectedLayout><DashboardPage /></ProtectedLayout>} />
        <Route path="/diagnose" element={<ProtectedLayout><DiagnosePage /></ProtectedLayout>} />
        <Route path="/equipment" element={<ProtectedLayout><EquipmentPage /></ProtectedLayout>} />
        <Route path="/equipment/:assetTag" element={<ProtectedLayout><EquipmentDetailPage /></ProtectedLayout>} />
        <Route path="/knowledge" element={<ProtectedLayout><KnowledgePage /></ProtectedLayout>} />
        <Route path="/eval" element={<ProtectedLayout><EvalPage /></ProtectedLayout>} />
        <Route path="/reports" element={<ProtectedLayout><ReportsPage /></ProtectedLayout>} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
