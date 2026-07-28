import type { BusinessStatus } from '../types/dashboard'

type Props = {
  businesses: BusinessStatus[]
  onOpenPortfolio: () => void
  onRunDigest: () => void
}

export function BusinessStatusPanel({ businesses, onOpenPortfolio, onRunDigest }: Props) {
  return (
    <article className="panel business-status">
      <h3>All Businesses Status</h3>
      <ul>
        {businesses.map((business) => (
          <li key={business.name}>
            <strong>{business.name}</strong>
            <span
              className={`pill ${
                business.health === 'Healthy' ? 'ok' : business.health === 'Watch' ? 'warn' : 'bad'
              }`}
            >
              {business.health}
            </span>
            <em>
              {business.trend} | Incidents: {business.openIncidents}
            </em>
          </li>
        ))}
      </ul>
      <div className="inline-actions">
        <button className="btn ghost" onClick={onOpenPortfolio}>Open Portfolio</button>
        <button className="btn ghost" onClick={onRunDigest}>Run Digest</button>
      </div>
    </article>
  )
}
