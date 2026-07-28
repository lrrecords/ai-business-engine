import { useEffect, useMemo, useRef, useState } from 'react'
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
  actionType?: string
  message?: string
  createdAt?: string
  updatedAt?: string
}

type ApprovalListResponse = {
  count: number
  items: ApprovalRecord[]
}

type EscalationRecord = {
  escalationId: string
  severity: string
  message?: string
  createdAt?: string
}

type EscalationListResponse = {
  count: number
  items: EscalationRecord[]
}

type ActivityItem = {
  id: string
  type: 'approval' | 'escalation'
  status: string
  message: string
  createdAt: string
}

type RepoTriageSummary = {
  generatedAt: string
  totalAnalyzed: number
  integrateNow: number
  watchlist: number
  discardForNow: number
  source?: string
}

type WorkflowHealthSummary = {
  generatedAt: string
  successRate: number
  timedOut24h: number
  openIncidents: number
  activeFlows: number
  source?: string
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

const TRIAGE_SUMMARY_URL =
  (import.meta.env.VITE_TRIAGE_SUMMARY_URL as string | undefined)?.trim() || '/data/repo-triage-summary.json'

const WORKFLOW_HEALTH_URL =
  (import.meta.env.VITE_WORKFLOW_HEALTH_URL as string | undefined)?.trim() || '/data/workflow-health-summary.json'

const POLL_INTERVAL_MS = Number(import.meta.env.VITE_GATEWAY_POLL_INTERVAL_MS || '15000')

const businesses = [
  { name: 'LR Records', health: 'Healthy', trend: '+8.3%', openIncidents: 0 },
  { name: 'Studio Ops', health: 'Watch', trend: '+1.1%', openIncidents: 1 },
  { name: 'Digital Products', health: 'Incident', trend: '-2.4%', openIncidents: 2 },
]

function App() {
  const [ideas, setIdeas] = useState<Idea[]>([])
  const [toast, setToast] = useState('')
  const [isSubmittingIdea, setIsSubmittingIdea] = useState(false)
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [approvalCount, setApprovalCount] = useState<number | null>(null)
  const [pendingApprovals, setPendingApprovals] = useState<number | null>(null)
  const [escalationCount, setEscalationCount] = useState<number | null>(null)
  const [activityFeed, setActivityFeed] = useState<ActivityItem[]>([])
  const [triageSummary, setTriageSummary] = useState<RepoTriageSummary | null>(null)
  const [triageStatus, setTriageStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [workflowHealth, setWorkflowHealth] = useState<WorkflowHealthSummary | null>(null)
  const [workflowStatus, setWorkflowStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [lastGatewayStatus, setLastGatewayStatus] = useState('Unknown')
  const toastTimerRef = useRef<number | null>(null)

  const latestIdea = useMemo(() => ideas[0], [ideas])
  const kpiCards = useMemo(
    () => [
      {
        label: 'Pending Approvals',
        value: String(pendingApprovals ?? 0),
        detail: approvalCount !== null ? `${approvalCount} total approvals` : 'Waiting for gateway data',
        tone: (pendingApprovals ?? 0) > 0 ? 'danger' : 'good',
      },
      {
        label: 'Timed Out (24h)',
        value: String(workflowHealth?.timedOut24h ?? 0),
        detail: (workflowHealth?.timedOut24h ?? 0) > 0 ? 'Escalation path active' : 'No timeout incidents',
        tone: (workflowHealth?.timedOut24h ?? 0) > 0 ? 'warn' : 'good',
      },
      {
        label: 'Workflow Success',
        value: `${(workflowHealth?.successRate ?? 93.4).toFixed(1)}%`,
        detail: workflowHealth ? `${workflowHealth.activeFlows} active flows` : 'Waiting for flow health snapshot',
        tone: (workflowHealth?.successRate ?? 0) >= 90 ? 'good' : 'warn',
      },
      {
        label: 'Open Incidents',
        value: String(workflowHealth?.openIncidents ?? 0),
        detail: (workflowHealth?.openIncidents ?? 0) > 0 ? 'Review timeout and rejection branches' : 'No open incidents',
        tone: (workflowHealth?.openIncidents ?? 0) > 0 ? 'warn' : 'good',
      },
    ],
    [approvalCount, pendingApprovals, workflowHealth],
  )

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

  const parseTriageSummary = (payload: unknown): RepoTriageSummary | null => {
    if (!payload || typeof payload !== 'object') {
      return null
    }

    const record = payload as Record<string, unknown>
    const generatedAt = typeof record.generatedAt === 'string' ? record.generatedAt : ''
    const totalAnalyzed = Number(record.totalAnalyzed)
    const integrateNow = Number(record.integrateNow)
    const watchlist = Number(record.watchlist)
    const discardForNow = Number(record.discardForNow)
    const source = typeof record.source === 'string' ? record.source : undefined

    if (!generatedAt) {
      return null
    }

    if (![totalAnalyzed, integrateNow, watchlist, discardForNow].every((value) => Number.isFinite(value))) {
      return null
    }

    return {
      generatedAt,
      totalAnalyzed,
      integrateNow,
      watchlist,
      discardForNow,
      source,
    }
  }

  const parseWorkflowHealth = (payload: unknown): WorkflowHealthSummary | null => {
    if (!payload || typeof payload !== 'object') {
      return null
    }

    const record = payload as Record<string, unknown>
    const generatedAt = typeof record.generatedAt === 'string' ? record.generatedAt : ''
    const successRate = Number(record.successRate)
    const timedOut24h = Number(record.timedOut24h)
    const openIncidents = Number(record.openIncidents)
    const activeFlows = Number(record.activeFlows)
    const source = typeof record.source === 'string' ? record.source : undefined

    if (!generatedAt) {
      return null
    }

    if (![successRate, timedOut24h, openIncidents, activeFlows].every((value) => Number.isFinite(value))) {
      return null
    }

    return {
      generatedAt,
      successRate,
      timedOut24h,
      openIncidents,
      activeFlows,
      source,
    }
  }

  const toActivityFeed = (approvals: ApprovalRecord[], escalations: EscalationRecord[]): ActivityItem[] => {
    const approvalItems = approvals.map((item) => ({
      id: `approval-${item.requestId}`,
      type: 'approval' as const,
      status: item.status || 'pending',
      message: item.message || item.actionType || 'Approval request created',
      createdAt: item.updatedAt || item.createdAt || new Date().toISOString(),
    }))

    const escalationItems = escalations.map((item) => ({
      id: `escalation-${item.escalationId}`,
      type: 'escalation' as const,
      status: item.severity || 'high',
      message: item.message || 'Escalation triggered',
      createdAt: item.createdAt || new Date().toISOString(),
    }))

    return [...approvalItems, ...escalationItems]
      .sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime())
      .slice(0, 8)
  }

  const formatTimestamp = (value: string) => {
    const date = new Date(value)
    if (Number.isNaN(date.getTime())) {
      return 'unknown time'
    }
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  const fetchGatewaySnapshot = async (options?: { silent?: boolean }) => {
    try {
      const healthResponse = await fetch(`${APPROVAL_GATEWAY_BASE_URL}/health`)
      if (!healthResponse.ok) {
        throw new Error(`health check failed (${healthResponse.status})`)
      }

      const approvalsResponse = await fetch(`${APPROVAL_GATEWAY_BASE_URL}/api/approvals`)
      if (!approvalsResponse.ok) {
        throw new Error(`approvals fetch failed (${approvalsResponse.status})`)
      }

      const escalationsResponse = await fetch(`${APPROVAL_GATEWAY_BASE_URL}/api/escalations`)
      if (!escalationsResponse.ok) {
        throw new Error(`escalations fetch failed (${escalationsResponse.status})`)
      }

      const body = (await approvalsResponse.json()) as ApprovalListResponse
      const escalationsBody = (await escalationsResponse.json()) as EscalationListResponse
      const pending = body.items.filter((item) => item.status === 'pending').length

      setApprovalCount(body.count)
      setPendingApprovals(pending)
      setEscalationCount(escalationsBody.count)
      setActivityFeed(toActivityFeed(body.items, escalationsBody.items))
      setLastGatewayStatus('Online')
      if (!options?.silent) {
        showToast(`Refreshed approvals (${body.count} total)`)
      }
    } catch (error) {
      setLastGatewayStatus('Offline')
      setActivityFeed([])
      const message = error instanceof Error ? error.message : 'unknown error'
      if (!options?.silent) {
        showToast(`Refresh failed: ${message}`)
      }
    }
  }

  const fetchTriageSummary = async (options?: { silent?: boolean }) => {
    if (!options?.silent) {
      setTriageStatus('loading')
    }

    try {
      const response = await fetch(TRIAGE_SUMMARY_URL, { cache: 'no-store' })
      if (!response.ok) {
        throw new Error(`triage summary fetch failed (${response.status})`)
      }

      const payload = (await response.json()) as unknown
      const parsed = parseTriageSummary(payload)
      if (!parsed) {
        throw new Error('triage summary payload is invalid')
      }

      setTriageSummary(parsed)
      setTriageStatus('ready')
      if (!options?.silent) {
        showToast(`Loaded triage summary (${parsed.totalAnalyzed} analyzed)`)
      }
    } catch (error) {
      setTriageStatus('error')
      if (!options?.silent) {
        const message = error instanceof Error ? error.message : 'unknown error'
        showToast(`Triage load failed: ${message}`)
      }
    }
  }

  const fetchWorkflowHealth = async (options?: { silent?: boolean }) => {
    if (!options?.silent) {
      setWorkflowStatus('loading')
    }

    try {
      const response = await fetch(WORKFLOW_HEALTH_URL, { cache: 'no-store' })
      if (!response.ok) {
        throw new Error(`workflow health fetch failed (${response.status})`)
      }

      const payload = (await response.json()) as unknown
      const parsed = parseWorkflowHealth(payload)
      if (!parsed) {
        throw new Error('workflow health payload is invalid')
      }

      setWorkflowHealth(parsed)
      setWorkflowStatus('ready')
      if (!options?.silent) {
        showToast(`Loaded workflow health (${parsed.successRate.toFixed(1)}% success)`)
      }
    } catch (error) {
      setWorkflowStatus('error')
      if (!options?.silent) {
        const message = error instanceof Error ? error.message : 'unknown error'
        showToast(`Workflow health load failed: ${message}`)
      }
    }
  }

  const refreshApprovals = async () => {
    setIsRefreshing(true)
    try {
      await Promise.all([
        fetchGatewaySnapshot({ silent: true }),
        fetchTriageSummary({ silent: true }),
        fetchWorkflowHealth({ silent: true }),
      ])
      showToast('Command Center data refreshed')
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
      await fetchGatewaySnapshot({ silent: true })
    } catch (error) {
      const message = error instanceof Error ? error.message : 'unknown error'
      showToast(`Queue failed: ${message}`)
    } finally {
      setIsSubmittingIdea(false)
    }
  }

  useEffect(() => {
    void fetchGatewaySnapshot({ silent: true })
    void fetchTriageSummary({ silent: true })
    void fetchWorkflowHealth({ silent: true })

    const interval = window.setInterval(() => {
      void fetchGatewaySnapshot({ silent: true })
      void fetchTriageSummary({ silent: true })
      void fetchWorkflowHealth({ silent: true })
    }, Number.isFinite(POLL_INTERVAL_MS) && POLL_INTERVAL_MS >= 3000 ? POLL_INTERVAL_MS : 15000)

    return () => {
      window.clearInterval(interval)
    }
  }, [])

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
          <p>
            Live command and risk posture
            {workflowStatus === 'ready' && workflowHealth
              ? ` | ${workflowHealth.activeFlows} active flows | Snapshot ${formatTimestamp(workflowHealth.generatedAt)}`
              : workflowStatus === 'error'
                ? ' | Workflow health unavailable'
                : ''}
          </p>
        </section>

        <section className="kpi-grid">
          {kpiCards.map((kpi) => (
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
            <p>
              Integrate: {triageSummary?.integrateNow ?? 27} | Watch: {triageSummary?.watchlist ?? 62} | Discard:{' '}
              {triageSummary?.discardForNow ?? 11}
            </p>
            <p className="mini-note">
              {triageStatus === 'loading' && 'Loading triage summary...'}
              {triageStatus === 'error' && 'Could not load triage summary; showing defaults.'}
              {triageStatus === 'ready' && triageSummary
                ? `Analyzed ${triageSummary.totalAnalyzed} repos at ${formatTimestamp(triageSummary.generatedAt)}${triageSummary.source ? ` | ${triageSummary.source}` : ''}`
                : triageStatus === 'idle'
                  ? 'Latest triage is approval-gated and audit tracked.'
                  : ''}
            </p>
            <button className="btn ghost wide" onClick={() => openExternal(TRIAGE_REPORT_URL)}>
              Open Triage Report
            </button>
          </article>

          <article className="panel">
            <h3>Execution Impact</h3>
            <p className="metric small">4h 35m saved today</p>
            <p>Tasks completed: 38</p>
            <p>Approval SLA avg: 6m 12s</p>
            <p className="mini-note">Escalations: {escalationCount ?? 'n/a'}</p>
            <button className="btn ghost wide" onClick={() => openExternal(AUDIT_TRAIL_URL)}>
              Open Audit Trail
            </button>
          </article>
        </section>

        <section className="panel activity-panel">
          <h3>Live Activity Feed</h3>
          {activityFeed.length === 0 ? (
            <p className="mini-note">No activity loaded yet. Keep the gateway running and click Refresh if needed.</p>
          ) : (
            <ul className="activity-feed">
              {activityFeed.map((item) => (
                <li key={item.id}>
                  <span className={`pill ${item.type === 'escalation' ? 'bad' : item.status === 'approved' ? 'ok' : item.status === 'rejected' ? 'bad' : 'warn'}`}>
                    {item.type === 'escalation' ? 'Escalation' : item.status}
                  </span>
                  <strong>{item.message}</strong>
                  <em>{formatTimestamp(item.createdAt)}</em>
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>

      <div className={`toast ${toast ? 'show' : ''}`} aria-live="polite">
        {toast}
      </div>
    </div>
  )
}

export default App
