type Props = {
  escalationCount: number | null
  onOpenAuditTrail: () => void
}

export function ExecutionImpactCard({ escalationCount, onOpenAuditTrail }: Props) {
  return (
    <article className="panel">
      <h3>Execution Impact</h3>
      <p className="metric small">4h 35m saved today</p>
      <p>Tasks completed: 38</p>
      <p>Approval SLA avg: 6m 12s</p>
      <p className="mini-note">Escalations: {escalationCount ?? 'n/a'}</p>
      <button className="btn ghost wide" onClick={onOpenAuditTrail}>
        Open Audit Trail
      </button>
    </article>
  )
}
