import { useEffect, useState } from 'react'
import type { ApprovalListResponse, ApprovalRecord } from '../types/dashboard'

const APPROVAL_GATEWAY_BASE_URL =
  (import.meta.env.VITE_APPROVAL_GATEWAY_BASE_URL as string | undefined)?.trim() ||
  'http://127.0.0.1:8787'

export function ApprovalsPage() {
  const [items, setItems] = useState<ApprovalRecord[]>([])
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')

  const load = async () => {
    try {
      const response = await fetch(`${APPROVAL_GATEWAY_BASE_URL}/api/approvals`)
      if (!response.ok) {
        throw new Error('approval fetch failed')
      }
      const body = (await response.json()) as ApprovalListResponse
      setItems(body.items)
      setStatus('ready')
    } catch {
      setStatus('error')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  return (
    <main className="dashboard route-page">
      <section className="panel section-title">
        <h2>Approvals</h2>
        <p>Approval queue, decisions, and SLA tracking.</p>
      </section>

      <section className="panel">
        <div className="inline-actions">
          <button className="btn ghost" onClick={() => void load()}>
            Refresh Queue
          </button>
          <button className="btn primary" onClick={() => window.open(`${APPROVAL_GATEWAY_BASE_URL}/api/approvals`, '_blank', 'noopener,noreferrer')}>
            Open Raw API
          </button>
        </div>
        {status === 'error' ? (
          <p className="mini-note">Unable to reach approval gateway. Verify endpoint and CORS settings.</p>
        ) : (
          <ul className="activity-feed">
            {items.slice(0, 20).map((item) => (
              <li key={item.requestId}>
                <span className={`pill ${item.status === 'approved' ? 'ok' : item.status === 'rejected' ? 'bad' : 'warn'}`}>
                  {item.status}
                </span>
                <strong>{item.message || item.actionType || 'Approval request'}</strong>
                <em>{item.updatedAt || item.createdAt || 'pending timestamp'}</em>
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  )
}
