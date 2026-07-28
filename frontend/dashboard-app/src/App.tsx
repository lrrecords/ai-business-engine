import { useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import './App.css'

type Idea = {
  requestId?: string
  status?: string
  title: string
  business: string
  priority: string
  risk: string
  outcome: string
}

type ApprovalRecord = {
  requestId: string
  status: string
}

type ApprovalListResponse = {
  count: number
  items: ApprovalRecord[]
}

const APPROVAL_GATEWAY_BASE_URL =
  (import.meta.env.VITE_APPROVAL_GATEWAY_BASE_URL as string | undefined)?.trim() ||
  'http://127.0.0.1:8787'

const TRIAGE_REPORT_URL =
  (import.meta.env.VITE_TRIAGE_REPORT_URL as string | undefined)?.trim() ||
  'https://github.com/lrrecords/ai-business-engine/blob/main/docs/REPO-TRIAGE-REPORT.md'

const AUDIT_TRAIL_URL =
  (import.meta.env.VITE_AUDIT_TRAIL_URL as string | undefined)?.trim() ||
  'https://github.com/lrrecords/ai-business-engine/blob/main/docs/REPO-OPS-RUNBOOK.md'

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
  const [isSubmittingIdea, setIsSubmittingIdea] = useState(false)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [approvalCount, setApprovalCount] = useState<number | null>(null)
  const [lastGatewayStatus, setLastGatewayStatus] = useState('Unknown')
  const toastTimerRef = useRef<number | null>(null)

  const latestIdea = useMemo(() => ideas[0], [ideas])

  const showToast = (message: string) => {
    setToast(message)
    if (toastTimerRef.current !== null) {
      window.clearTimeout(toastTimerRef.current)
    }
    toastTimerRef.current = window.setTimeout(() => setToast(''), 2200)
  }

  const openExternal = (url: string) => {
    window.open(url, '_blank', 'noopener,noreferrer')
  }

  const refreshApprovals = async () => {
    setIsRefreshing(true)
    try {
      const healthResponse = await fetch(`${APPROVAL_GATEWAY_BASE_URL}/health`)
      if (!healthResponse.ok) {
        throw new Error(`health check failed (${healthResponse.status})`)
      }

      const approvalsResponse = await fetch(`${APPROVAL_GATEWAY_BASE_URL}/api/approvals`)
      if (!approvalsResponse.ok) {
        throw new Error(`approvals fetch failed (${approvalsResponse.status})`)
      }

      const body = (await approvalsResponse.json()) as ApprovalListResponse
      setApprovalCount(body.count)
      setLastGatewayStatus('Online')
      showToast(`Refreshed approvals (${body.count} total)`)
    } catch (error) {
      setLastGatewayStatus('Offline')
      const message = error instanceof Error ? error.message : 'unknown error'
      showToast(`Refresh failed: ${message}`)
    } finally {
      setIsRefreshing(false)
    }
  }

  const openApprovals = () => {
    openExternal(`${APPROVAL_GATEWAY_BASE_URL}/api/approvals`)
  }

  const onIdeaSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const payload: Idea = {
      title: String(form.get('title') || ''),
      business: String(form.get('business') || 'LR Records'),
      priority: String(form.get('priority') || 'High'),
      risk: String(form.get('risk') || 'Medium'),
      outcome: String(form.get('outcome') || ''),
    }

    setIsSubmittingIdea(true)
    try {
      const response = await fetch(`${APPROVAL_GATEWAY_BASE_URL}/api/approvals`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          channel: ['telegram', 'whatsapp'],
          actionType: 'idea_intake',
          risk: payload.risk.toLowerCase(),
          message: `New idea submission: ${payload.title}`,
          metadata: {
            business: payload.business,
            priority: payload.priority,
            outcome: payload.outcome,
          },
        }),
      })

      if (!response.ok) {
        throw new Error(`submit failed (${response.status})`)
      }

      const approval = (await response.json()) as ApprovalRecord
      setIdeas((prev) => [{ ...payload, requestId: approval.requestId, status: approval.status }, ...prev].slice(0, 8))
      setLastGatewayStatus('Online')
      setApprovalCount((prev) => (prev === null ? 1 : prev + 1))
      event.currentTarget.reset()
      showToast(`Queued approval ${approval.requestId.slice(0, 8)} for ${payload.title}`)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'unknown error'
      showToast(`Queue failed: ${message}`)
    } finally {
      setIsSubmittingIdea(false)
    }
  }

  return (
    <div className="app-shell">
      <div className="bg-grid" />

      <header className="topbar">
        <div>
          <p className="kicker">ai-business-engine</p>
          <h1>Command Center</h1>
          <p className="mini-note status-line">
            Approval Gateway: <span className={`pill ${lastGatewayStatus === 'Online' ? 'ok' : 'bad'}`}>{lastGatewayStatus}</span>
            {approvalCount !== null ? ` | Approvals: ${approvalCount}` : ''}
          </p>
        </div>
        <div className="topbar-actions">
          <button className="btn ghost" onClick={refreshApprovals} disabled={isRefreshing}>
            {isRefreshing ? 'Refreshing...' : 'Refresh'}
          </button>
          <button className="btn primary" onClick={openApprovals}>
            Open Approvals
          </button>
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
              <button type="submit" className="btn primary wide" disabled={isSubmittingIdea}>
                {isSubmittingIdea ? 'Submitting...' : 'Send to Agent Build Queue'}
              </button>
            </form>
            <div className="mini-note">
              {latestIdea
                ? `Latest idea: ${latestIdea.title} (${latestIdea.business}, ${latestIdea.priority})${latestIdea.requestId ? ` | Request ${latestIdea.requestId.slice(0, 8)}` : ''}`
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
            <button className="btn ghost wide" onClick={() => openExternal(TRIAGE_REPORT_URL)}>
              Open Triage Report
            </button>
          </article>

          <article className="panel">
            <h3>Execution Impact</h3>
            <p className="metric small">4h 35m saved today</p>
            <p>Tasks completed: 38</p>
            <p>Approval SLA avg: 6m 12s</p>
            <button className="btn ghost wide" onClick={() => openExternal(AUDIT_TRAIL_URL)}>
              Open Audit Trail
            </button>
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
