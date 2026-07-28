type Props = {
  onRunSync: () => void
  onStartRoutine: () => void
}

export function MaestroPanel({ onRunSync, onStartRoutine }: Props) {
  return (
    <article className="panel maestro">
      <h3>Maestro Control</h3>
      <p className="service-state">
        Service: <span className="pill ok">Online</span>
      </p>
      <dl>
        <div>
          <dt>Queue Depth</dt>
          <dd>7</dd>
        </div>
        <div>
          <dt>Failed Jobs</dt>
          <dd>1</dd>
        </div>
        <div>
          <dt>Active Campaigns</dt>
          <dd>4</dd>
        </div>
        <div>
          <dt>Last Sync</dt>
          <dd>2m ago</dd>
        </div>
      </dl>
      <div className="inline-actions">
        <button className="btn ghost" onClick={onRunSync}>Run Sync</button>
        <button className="btn primary" onClick={onStartRoutine}>Start Label Ops Routine</button>
      </div>
    </article>
  )
}
