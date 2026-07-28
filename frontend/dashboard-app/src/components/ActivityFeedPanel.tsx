import type { ActivityItem } from '../types/dashboard'

type Props = {
  items: ActivityItem[]
  formatTimestamp: (value: string) => string
}

export function ActivityFeedPanel({ items, formatTimestamp }: Props) {
  return (
    <section className="panel activity-panel">
      <h3>Live Activity Feed</h3>
      {items.length === 0 ? (
        <p className="mini-note">No activity loaded yet. Keep the gateway running and click Refresh if needed.</p>
      ) : (
        <ul className="activity-feed">
          {items.map((item) => (
            <li key={item.id}>
              <span
                className={`pill ${
                  item.type === 'escalation' ? 'bad' : item.status === 'approved' ? 'ok' : item.status === 'rejected' ? 'bad' : 'warn'
                }`}
              >
                {item.type === 'escalation' ? 'Escalation' : item.status}
              </span>
              <strong>{item.message}</strong>
              <em>{formatTimestamp(item.createdAt)}</em>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
