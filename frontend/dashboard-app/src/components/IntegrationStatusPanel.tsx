import { NavLink } from 'react-router-dom'
import type { IntegrationStatusItem } from '../types/dashboard'

type Props = {
  items: IntegrationStatusItem[]
}

const stateClass: Record<IntegrationStatusItem['state'], string> = {
  live: 'ok',
  mock: 'neutral',
  stub: 'warn',
}

const stateLabel: Record<IntegrationStatusItem['state'], string> = {
  live: 'Live',
  mock: 'Mock',
  stub: 'Stub',
}

export function IntegrationStatusPanel({ items }: Props) {
  return (
    <section className="panel integration-panel">
      <h3>Integration Status</h3>
      <p className="mini-note">Quick visibility into what is live, mocked, or still stubbed.</p>
      <ul className="integration-list">
        {items.map((item) => (
          <li key={item.key}>
            <div>
              <strong>{item.label}</strong>
              <p>{item.detail}</p>
            </div>
            <span className={`pill ${stateClass[item.state]}`}>{stateLabel[item.state]}</span>
            <NavLink className="btn ghost" to={item.route}>
              Open
            </NavLink>
          </li>
        ))}
      </ul>
    </section>
  )
}
