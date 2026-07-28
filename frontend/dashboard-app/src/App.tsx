import { BrowserRouter, NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { CommandCenterPage } from './pages/CommandCenterPage'
import { SimplePlaceholderPage } from './pages/SimplePlaceholderPage'
import './App.css'
function App() {
  return (
    <BrowserRouter>
      <div className="app-shell">
        <div className="bg-grid" />

        <nav className="route-nav" aria-label="Primary">
          <NavLink to="/" end>
            Command Center
          </NavLink>
          <NavLink to="/approvals">Approvals</NavLink>
          <NavLink to="/portfolio">Portfolio</NavLink>
          <NavLink to="/trading">Trading</NavLink>
          <NavLink to="/audit">Audit</NavLink>
        </nav>

        <Routes>
          <Route path="/" element={<CommandCenterPage />} />
          <Route
            path="/approvals"
            element={<SimplePlaceholderPage title="Approvals" description="Approval queue, decisions, and SLA tracking." />}
          />
          <Route
            path="/portfolio"
            element={<SimplePlaceholderPage title="Portfolio" description="Business health, allocation, and execution throughput." />}
          />
          <Route
            path="/trading"
            element={<SimplePlaceholderPage title="Trading" description="Paper-mode strategy control and risk monitors." />}
          />
          <Route
            path="/audit"
            element={<SimplePlaceholderPage title="Audit Trail" description="Execution logs, incidents, and immutable approvals history." />}
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </div>
    </BrowserRouter>
  )
}

export default App
