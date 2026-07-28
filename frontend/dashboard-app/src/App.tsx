import { useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import './App.css'

type Idea = {
  title: string
  business: string
  priority: string
  risk: string
  outcome: string
}

const businesses = [
  { name: 'LR Records', health: 'Healthy', trend: '+8.3%', openIncidents: 0 },
  { name: 'Studio Ops', health: 'Watch', trend: '+1.1%', openIncidents: 1 },
  { name: 'Digital Products', health: 'Incident', trend: '-2.4%', openIncidents: 2 },
]

const kpis = [
  { label: 'Pending Approvals', value: '12', detail: '+4 in last hour', tone: 'danger' },
  { label: 'Timed Out (24h)', value: '2', detail: 'Escalation active', tone: 'warn' },
  { label: 'Workflow Success', value: '93.4%', detail: '+1.2% vs yesterday', tone: 'good' },
  { label: 'Open Incidents', value: '1', detail: 'Flow 08 timeout branch', tone: 'warn' },
]

function App() {
  const [ideas, setIdeas] = useState<Idea[]>([])
  const [toast, setToast] = useState('')
  const toastTimerRef = useRef<number | null>(null)

  const latestIdea = useMemo(() => ideas[0], [ideas])

  const showToast = (message: string) => {
    setToast(message)
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current)
    }
    toastTimerRef.current = window.setTimeout(() => setToast(''), 2200)
  }

  const onIdeaSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const payload: Idea = {
      title: String(form.get('title') || ''),
      business: String(form.get('business') || 'LR Records'),
      priority: String(form.get('priority') || 'High'),
      risk: String(form.get('risk') || 'Medium'),
      outcome: String(form.get('outcome') || ''),
    }
    setIdeas((prev) => [payload, ...prev].slice(0, 8))
    event.currentTarget.reset()
    showToast(`Queued: ${payload.title} (${payload.business})`)
  }

  return (
    <div className="app-shell">
      <div className="bg-grid" />

      <header className="topbar">
        <div>
          <p className="kicker">ai-business-engine</p>
          <h1>Command Center</h1>
        </div>
        <div className="topbar-actions">
          <button className="btn ghost">Refresh</button>
          <button className="btn primary">Open Approvals</button>
        </div>
      </header>

      <main className="dashboard">
        <section className="panel section-title">
          <h2>Critical Ops</h2>
          <p>Live command and risk posture</p>
        </section>

        <section className="kpi-grid">
          {kpis.map((kpi) => (
            <article key={kpi.label} className={`panel kpi ${kpi.tone === 'danger' ? 'urgent' : ''}`}>
              <h3>{kpi.label}</h3>
              <p className="metric">{kpi.value}</p>
              <p className={`delta ${kpi.tone}`}>{kpi.detail}</p>
            </article>
          ))}
        </section>

        <section className="panel section-title">
          <h2>Build and Operate</h2>
          <p>Ideas, business portfolio, and Maestro command surface</p>
        </section>

        <section className="triple-grid">
          <article className="panel idea-intake">
            <h3>Idea Intake</h3>
            <form onSubmit={onIdeaSubmit}>
              <label>
                Title
                <input name="title" placeholder="AI pre-order launch automations" required />
              </label>
              <label>
                Business
                <select name="business">
                  <option>LR Records</option>
                  <option>Studio Ops</option>
                  <option>Digital Products</option>
                </select>
              </label>
              <label>
                Outcome
                <textarea
                  name="outcome"
                  rows={2}
                  placeholder="Generate, test, and deploy campaign sequence in 24h"
                />
              </label>
              <div className="form-row">
                <label>
                  Priority
                  <select name="priority">
                    <option>High</option>
                    <option>Medium</option>
                    <option>Low</option>
                  </select>
                </label>
                <label>
                  Risk
                  <select name="risk">
                    <option>Medium</option>
                    <option>High</option>
                    <option>Low</option>
                  </select>
                </label>
              </div>
              <button type="submit" className="btn primary wide">
                Send to Agent Build Queue
              </button>
            </form>
            <div className="mini-note">
              {latestIdea
                ? `Latest idea: ${latestIdea.title} (${latestIdea.business}, ${latestIdea.priority})`
                : 'No submitted ideas yet in this session.'}
            </div>
          </article>

          <article className="panel business-status">
            <h3>All Businesses Status</h3>
            <ul>
              {businesses.map((business) => (
                <li key={business.name}>
                  <strong>{business.name}</strong>
                  <span
                    className={`pill ${
                      business.health === 'Healthy'
                        ? 'ok'
                        : business.health === 'Watch'
                          ? 'warn'
                          : 'bad'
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
              <button className="btn ghost">Open Portfolio</button>
              <button className="btn ghost">Run Digest</button>
            </div>
          </article>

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
              <button className="btn ghost">Run Sync</button>
              <button className="btn primary">Start Label Ops Routine</button>
            </div>
          </article>
        </section>

        <section className="panel section-title">
          <h2>Expansion and Intelligence</h2>
          <p>Trading, repository intelligence, and execution impact</p>
        </section>

        <section className="triple-grid lower">
          <article className="panel trading">
            <h3>Trading Hub</h3>
            <p>
              Mode: <span className="pill neutral">Paper</span>
            </p>
            <p>Strategies: 6 | Alerts: 3 | PnL (sim): +2.1%</p>
            <p className="mini-note">Target blend: Intellectia + OctoBot + TradingView behavior</p>
            <button className="btn primary wide">Open Trading Section</button>
          </article>

          <article className="panel">
            <h3>Repo Intelligence</h3>
            <p>Integrate: 27 | Watch: 62 | Discard: 11</p>
            <p className="mini-note">Latest triage is approval-gated and audit tracked.</p>
            <button className="btn ghost wide">Open Triage Report</button>
          </article>

          <article className="panel">
            <h3>Execution Impact</h3>
            <p className="metric small">4h 35m saved today</p>
            <p>Tasks completed: 38</p>
            <p>Approval SLA avg: 6m 12s</p>
            <button className="btn ghost wide">Open Audit Trail</button>
          </article>
        </section>
      </main>

      <div className={`toast ${toast ? 'show' : ''}`} aria-live="polite">
        {toast}
      </div>
    </div>
  )
}

export default App
