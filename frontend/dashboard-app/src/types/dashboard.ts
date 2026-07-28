export type Idea = {
  requestId?: string
  status?: string
  title: string
  business: string
  priority: string
  risk: string
  outcome: string
}

export type ApprovalRecord = {
  requestId: string
  status: string
  actionType?: string
  message?: string
  createdAt?: string
  updatedAt?: string
}

export type ApprovalListResponse = {
  count: number
  items: ApprovalRecord[]
}

export type EscalationRecord = {
  escalationId: string
  severity: string
  message?: string
  createdAt?: string
}

export type EscalationListResponse = {
  count: number
  items: EscalationRecord[]
}

export type ActivityItem = {
  id: string
  type: 'approval' | 'escalation'
  status: string
  message: string
  createdAt: string
}

export type RepoTriageSummary = {
  generatedAt: string
  totalAnalyzed: number
  integrateNow: number
  watchlist: number
  discardForNow: number
  source?: string
}

export type WorkflowHealthSummary = {
  generatedAt: string
  successRate: number
  timedOut24h: number
  openIncidents: number
  activeFlows: number
  source?: string
}

export type KpiCard = {
  label: string
  value: string
  detail: string
  tone: 'good' | 'warn' | 'danger'
}

export type BusinessStatus = {
  name: string
  health: 'Healthy' | 'Watch' | 'Incident'
  trend: string
  openIncidents: number
}

export type TradingStrategy = {
  name: string
  status: 'online' | 'paused' | 'degraded'
  pair: string
  timeframe: string
  pnlPercent: number
  signal: 'buy' | 'sell' | 'hold'
}

export type TradingAlert = {
  id: string
  severity: 'low' | 'medium' | 'high'
  message: string
  createdAt: string
}

export type TradingDashboardSnapshot = {
  generatedAt: string
  mode: 'paper' | 'live'
  equityUsd: number
  dayPnlPercent: number
  maxDrawdownPercent: number
  openPositions: number
  winRatePercent: number
  source?: string
  strategies: TradingStrategy[]
  alerts: TradingAlert[]
}

export type IntegrationState = 'live' | 'mock' | 'stub'

export type IntegrationStatusItem = {
  key: string
  label: string
  state: IntegrationState
  detail: string
  route: string
}
