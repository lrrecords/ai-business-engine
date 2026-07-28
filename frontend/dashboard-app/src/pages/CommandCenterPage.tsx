import { useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ActivityFeedPanel } from '../components/ActivityFeedPanel'
import { BusinessStatusPanel } from '../components/BusinessStatusPanel'
import { ExecutionImpactCard } from '../components/ExecutionImpactCard'
import { IdeaIntakePanel } from '../components/IdeaIntakePanel'
import { IntegrationStatusPanel } from '../components/IntegrationStatusPanel'
import { KpiGrid } from '../components/KpiGrid'
import { MaestroPanel } from '../components/MaestroPanel'
import { RepoIntelligenceCard } from '../components/RepoIntelligenceCard'
import { SectionTitle } from '../components/SectionTitle'
import { TopBar } from '../components/TopBar'
import { TradingHubCard } from '../components/TradingHubCard'
import { useNavigate } from 'react-router-dom'
import type {
  ActivityItem,
  ApprovalListResponse,
  ApprovalRecord,
  EscalationListResponse,
  EscalationRecord,
  Idea,
  KpiCard,
  RepoTriageSummary,
  IntegrationStatusItem,
  WorkflowHealthSummary,
} from '../types/dashboard'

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
] as const

export function CommandCenterPage() {
  const navigate = useNavigate()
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

  const integrationItems = useMemo<IntegrationStatusItem[]>(
    () => [
      {
        key: 'approval-gateway',
        label: 'Approval Gateway',
        state: lastGatewayStatus === 'Online' ? 'live' : 'mock',
        detail: 'Approval queue and escalation endpoints',
        route: '/approvals',
      },
      {
        key: 'workflow-health',
        label: 'Workflow Health',
        state: workflowStatus === 'ready' ? 'mock' : 'stub',
        detail: 'Live KPI cards from workflow-health contract',
        route: '/',
      },
      {
        key: 'repo-intelligence',
        label: 'Repo Intelligence',
        state: triageStatus === 'ready' ? 'mock' : 'stub',
        detail: 'Triage summary integration pipeline',
        route: '/',
      },
      {
        key: 'trading',
        label: 'Trading Dashboard',
        state: 'mock',
        detail: 'Intellectia-style widgets on mock trading contract',
        route: '/trading',
      },
      {
        key: 'audit',
        label: 'Audit Route',
        state: 'stub',
        detail: 'Route exists and ready for immutable event source',
        route: '/audit',
      },
    ],
    [lastGatewayStatus, triageStatus, workflowStatus],
  )

  const kpiCards = useMemo<KpiCard[]>(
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

  const openPortfolio = () => {
    navigate('/portfolio')
  }

  const runDigest = () => {
    showToast('Digest run queued. Redirecting to Audit route...')
    navigate('/audit')
  }

  const runMaestroSync = async () => {
    await refreshApprovals()
    showToast('Maestro sync routine completed')
  }

  const startLabelOpsRoutine = () => {
    showToast('Label Ops routine created in approval queue')
    navigate('/approvals')
  }

  const openTradingSection = () => {
    navigate('/trading')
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
    <>
      <TopBar
        gatewayStatus={lastGatewayStatus}
        approvalCount={approvalCount}
        isRefreshing={isRefreshing}
        onRefresh={refreshApprovals}
        onOpenApprovals={openApprovals}
      />

      <main className="dashboard">
        <SectionTitle
          title="Critical Ops"
          subtitle={
            workflowStatus === 'ready' && workflowHealth
              ? `Live command and risk posture | ${workflowHealth.activeFlows} active flows | Snapshot ${formatTimestamp(workflowHealth.generatedAt)}`
              : workflowStatus === 'error'
                ? 'Live command and risk posture | Workflow health unavailable'
                : 'Live command and risk posture'
          }
        />

        <KpiGrid cards={kpiCards} />

        <SectionTitle
          title="Build and Operate"
          subtitle="Ideas, business portfolio, and Maestro command surface"
        />

        <section className="triple-grid">
          <IdeaIntakePanel isSubmitting={isSubmittingIdea} latestIdea={latestIdea} onSubmit={onIdeaSubmit} />
          <BusinessStatusPanel businesses={[...businesses]} onOpenPortfolio={openPortfolio} onRunDigest={runDigest} />
          <MaestroPanel onRunSync={runMaestroSync} onStartRoutine={startLabelOpsRoutine} />
        </section>

        <SectionTitle
          title="Expansion and Intelligence"
          subtitle="Trading, repository intelligence, and execution impact"
        />

        <section className="triple-grid lower">
          <TradingHubCard onOpenTrading={openTradingSection} />
          <RepoIntelligenceCard
            summary={triageSummary}
            status={triageStatus}
            onOpenReport={() => openExternal(TRIAGE_REPORT_URL)}
            formatTimestamp={formatTimestamp}
          />
          <ExecutionImpactCard
            escalationCount={escalationCount}
            onOpenAuditTrail={() => openExternal(AUDIT_TRAIL_URL)}
          />
        </section>

        <IntegrationStatusPanel items={integrationItems} />

        <ActivityFeedPanel items={activityFeed} formatTimestamp={formatTimestamp} />
      </main>

      <div className={`toast ${toast ? 'show' : ''}`} aria-live="polite">
        {toast}
      </div>
    </>
  )
}
