import type { KpiCard } from '../types/dashboard'

type Props = {
  cards: KpiCard[]
}

export function KpiGrid({ cards }: Props) {
  return (
    <section className="kpi-grid">
      {cards.map((kpi) => (
        <article key={kpi.label} className={`panel kpi ${kpi.tone === 'danger' ? 'urgent' : ''}`}>
          <h3>{kpi.label}</h3>
          <p className="metric">{kpi.value}</p>
          <p className={`delta ${kpi.tone}`}>{kpi.detail}</p>
        </article>
      ))}
    </section>
  )
}
