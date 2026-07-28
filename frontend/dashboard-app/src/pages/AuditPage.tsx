export function AuditPage() {
  const events = [
    'Flow 08 approval timeout branch executed',
    'Repo triage summary refreshed from local contract',
    'Escalation dispatched to Telegram + WhatsApp relay',
    'Command Center refresh initiated by operator',
  ]

  return (
    <main className="dashboard route-page">
      <section className="panel section-title">
        <h2>Audit Trail</h2>
        <p>Execution logs, incidents, and immutable approvals history.</p>
      </section>

      <section className="panel">
        <h3>Recent Events</h3>
        <ul className="activity-feed">
          {events.map((event, index) => (
            <li key={event}>
              <span className="pill neutral">Event {index + 1}</span>
              <strong>{event}</strong>
              <em>Captured in demo mode</em>
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
