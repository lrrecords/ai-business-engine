import { BrowserRouter, NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { ApprovalsPage } from './pages/ApprovalsPage'
import { AuditPage } from './pages/AuditPage'
import { CommandCenterPage } from './pages/CommandCenterPage'
import { PortfolioPage } from './pages/PortfolioPage'
import { TradingPage } from './pages/TradingPage'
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
          <Route path="/approvals" element={<ApprovalsPage />} />
          <Route path="/portfolio" element={<PortfolioPage />} />
          <Route path="/trading" element={<TradingPage />} />
          <Route path="/audit" element={<AuditPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </div>
    </BrowserRouter>
  )
}

export default App
