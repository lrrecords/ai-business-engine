import type { BusinessStatus } from '../types/dashboard'
import { useNavigate } from 'react-router-dom'

const portfolioBusinesses: BusinessStatus[] = [
  { name: 'LR Records', health: 'Healthy', trend: '+8.3%', openIncidents: 0 },
  { name: 'Studio Ops', health: 'Watch', trend: '+1.1%', openIncidents: 1 },
  { name: 'Digital Products', health: 'Incident', trend: '-2.4%', openIncidents: 2 },
]

export function PortfolioPage() {
  const navigate = useNavigate()

  return (
    <main className="dashboard route-page">
      <section className="panel section-title">
        <h2>Portfolio</h2>
        <p>Business health, allocation, and execution throughput.</p>
      </section>

      <section className="triple-grid">
        {portfolioBusinesses.map((business) => (
          <article className="panel" key={business.name}>
            <h3>{business.name}</h3>
            <p>
              Health:{' '}
              <span className={`pill ${business.health === 'Healthy' ? 'ok' : business.health === 'Watch' ? 'warn' : 'bad'}`}>
                {business.health}
              </span>
            </p>
            <p>Trend: {business.trend}</p>
            <p>Open incidents: {business.openIncidents}</p>
            <div className="inline-actions">
              <button className="btn ghost" onClick={() => navigate('/')}>
                Open Workflows
              </button>
              <button className="btn ghost" onClick={() => navigate('/audit')}>
                Run Digest
              </button>
            </div>
          </article>
        ))}
      </section>
    </main>
  )
}
