import type { RepoTriageSummary } from '../types/dashboard'

type Props = {
  summary: RepoTriageSummary | null
  status: 'idle' | 'loading' | 'ready' | 'error'
  onOpenReport: () => void
  formatTimestamp: (value: string) => string
}

export function RepoIntelligenceCard({ summary, status, onOpenReport, formatTimestamp }: Props) {
  return (
    <article className="panel">
      <h3>Repo Intelligence</h3>
      <p>
        Integrate: {summary?.integrateNow ?? 27} | Watch: {summary?.watchlist ?? 62} | Discard: {summary?.discardForNow ?? 11}
      </p>
      <p className="mini-note">
        {status === 'loading' && 'Loading triage summary...'}
        {status === 'error' && 'Could not load triage summary; showing defaults.'}
        {status === 'ready' && summary
          ? `Analyzed ${summary.totalAnalyzed} repos at ${formatTimestamp(summary.generatedAt)}${summary.source ? ` | ${summary.source}` : ''}`
          : status === 'idle'
            ? 'Latest triage is approval-gated and audit tracked.'
            : ''}
      </p>
      <button className="btn ghost wide" onClick={onOpenReport}>
        Open Triage Report
      </button>
    </article>
  )
}
