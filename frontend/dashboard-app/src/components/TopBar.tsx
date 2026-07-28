type Props = {
  gatewayStatus: string
  approvalCount: number | null
  isRefreshing: boolean
  onRefresh: () => void
  onOpenApprovals: () => void
}

export function TopBar({ gatewayStatus, approvalCount, isRefreshing, onRefresh, onOpenApprovals }: Props) {
  return (
    <header className="topbar">
      <div>
        <p className="kicker">ai-business-engine</p>
        <h1>Command Center</h1>
        <p className="mini-note status-line">
          Approval Gateway: <span className={`pill ${gatewayStatus === 'Online' ? 'ok' : 'bad'}`}>{gatewayStatus}</span>
          {approvalCount !== null ? ` | Approvals: ${approvalCount}` : ''}
        </p>
      </div>
      <div className="topbar-actions">
        <button className="btn ghost" onClick={onRefresh} disabled={isRefreshing}>
          {isRefreshing ? 'Refreshing...' : 'Refresh'}
        </button>
        <button className="btn primary" onClick={onOpenApprovals}>
          Open Approvals
        </button>
      </div>
    </header>
  )
}
