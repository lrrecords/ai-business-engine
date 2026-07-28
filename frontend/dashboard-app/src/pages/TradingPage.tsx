import { useEffect, useMemo, useState } from 'react'
import type { TradingDashboardSnapshot } from '../types/dashboard'

const TRADING_DASHBOARD_URL =
  (import.meta.env.VITE_TRADING_DASHBOARD_URL as string | undefined)?.trim() || '/data/trading-dashboard.json'

const POLL_INTERVAL_MS = Number(import.meta.env.VITE_GATEWAY_POLL_INTERVAL_MS || '15000')

type FetchState = 'loading' | 'ready' | 'error'

function formatMoney(value: number) {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(value)
}

function formatTime(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return 'unknown time'
  }
  return date.toLocaleString()
}

function parseTradingPayload(payload: unknown): TradingDashboardSnapshot | null {
  if (!payload || typeof payload !== 'object') {
    return null
  }

  const record = payload as Record<string, unknown>
  if (typeof record.generatedAt !== 'string' || typeof record.mode !== 'string') {
    return null
  }

  const strategies = Array.isArray(record.strategies) ? record.strategies : []
  const alerts = Array.isArray(record.alerts) ? record.alerts : []

  return {
    generatedAt: record.generatedAt,
    mode: record.mode === 'live' ? 'live' : 'paper',
    equityUsd: Number(record.equityUsd || 0),
    dayPnlPercent: Number(record.dayPnlPercent || 0),
    maxDrawdownPercent: Number(record.maxDrawdownPercent || 0),
    openPositions: Number(record.openPositions || 0),
    winRatePercent: Number(record.winRatePercent || 0),
    source: typeof record.source === 'string' ? record.source : undefined,
    strategies: strategies
      .filter((entry) => entry && typeof entry === 'object')
      .map((entry) => {
        const s = entry as Record<string, unknown>
        return {
          name: String(s.name || 'Unnamed Strategy'),
          status: s.status === 'paused' || s.status === 'degraded' ? s.status : 'online',
          pair: String(s.pair || 'N/A'),
          timeframe: String(s.timeframe || 'N/A'),
          pnlPercent: Number(s.pnlPercent || 0),
          signal: s.signal === 'buy' || s.signal === 'sell' ? s.signal : 'hold',
        }
      }),
    alerts: alerts
      .filter((entry) => entry && typeof entry === 'object')
      .map((entry) => {
        const a = entry as Record<string, unknown>
        return {
          id: String(a.id || crypto.randomUUID()),
          severity: a.severity === 'high' || a.severity === 'medium' ? a.severity : 'low',
          message: String(a.message || 'Trading alert'),
          createdAt: String(a.createdAt || new Date().toISOString()),
        }
      }),
  }
}

export function TradingPage() {
  const [snapshot, setSnapshot] = useState<TradingDashboardSnapshot | null>(null)
  const [state, setState] = useState<FetchState>('loading')

  const loadTrading = async () => {
    try {
      const response = await fetch(TRADING_DASHBOARD_URL, { cache: 'no-store' })
      if (!response.ok) {
        throw new Error(`trading fetch failed (${response.status})`)
      }

      const payload = (await response.json()) as unknown
      const parsed = parseTradingPayload(payload)
      if (!parsed) {
        throw new Error('trading payload invalid')
      }

      setSnapshot(parsed)
      setState('ready')
    } catch {
      setState('error')
    }
  }

  useEffect(() => {
    void loadTrading()
    const interval = window.setInterval(() => {
      void loadTrading()
    }, Number.isFinite(POLL_INTERVAL_MS) && POLL_INTERVAL_MS >= 3000 ? POLL_INTERVAL_MS : 15000)

    return () => {
      window.clearInterval(interval)
    }
  }, [])

  const cards = useMemo(
    () => [
      { label: 'Equity', value: snapshot ? formatMoney(snapshot.equityUsd) : '--' },
      { label: 'Day PnL', value: snapshot ? `${snapshot.dayPnlPercent.toFixed(2)}%` : '--' },
      { label: 'Max Drawdown', value: snapshot ? `${snapshot.maxDrawdownPercent.toFixed(2)}%` : '--' },
      { label: 'Open Positions', value: snapshot ? String(snapshot.openPositions) : '--' },
      { label: 'Win Rate', value: snapshot ? `${snapshot.winRatePercent.toFixed(1)}%` : '--' },
    ],
    [snapshot],
  )

  return (
    <main className="dashboard route-page">
      <section className="panel section-title">
        <h2>Trading</h2>
        <p>
          Paper-mode strategy control and risk monitors.
          {snapshot ? ` | ${snapshot.mode.toUpperCase()} mode | Snapshot ${formatTime(snapshot.generatedAt)}` : ''}
        </p>
      </section>

      <section className="kpi-grid trading-kpi-grid">
        {cards.map((card) => (
          <article className="panel kpi" key={card.label}>
            <h3>{card.label}</h3>
            <p className="metric small">{card.value}</p>
          </article>
        ))}
      </section>

      <section className="triple-grid trading-layout">
        <article className="panel trading-strategies">
          <h3>Strategies</h3>
          {state === 'error' ? (
            <p className="mini-note">Could not load trading contract. Check data source configuration.</p>
          ) : (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Pair</th>
                  <th>Timeframe</th>
                  <th>Signal</th>
                  <th>PnL</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {(snapshot?.strategies || []).map((strategy) => (
                  <tr key={`${strategy.name}-${strategy.pair}`}>
                    <td>{strategy.name}</td>
                    <td>{strategy.pair}</td>
                    <td>{strategy.timeframe}</td>
                    <td>{strategy.signal.toUpperCase()}</td>
                    <td>{strategy.pnlPercent.toFixed(2)}%</td>
                    <td>
                      <span className={`pill ${strategy.status === 'online' ? 'ok' : strategy.status === 'paused' ? 'warn' : 'bad'}`}>
                        {strategy.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </article>

        <article className="panel trading-alerts">
          <h3>Risk Alerts</h3>
          <ul className="activity-feed">
            {(snapshot?.alerts || []).map((alert) => (
              <li key={alert.id}>
                <span className={`pill ${alert.severity === 'high' ? 'bad' : alert.severity === 'medium' ? 'warn' : 'neutral'}`}>
                  {alert.severity.toUpperCase()}
                </span>
                <strong>{alert.message}</strong>
                <em>{formatTime(alert.createdAt)}</em>
              </li>
            ))}
          </ul>
        </article>

        <article className="panel trading-contract">
          <h3>Contract Source</h3>
          <p className="mini-note">Source: {snapshot?.source || TRADING_DASHBOARD_URL}</p>
          <p className="mini-note">This page is mock-contract driven and ready for OctoBot adapter integration.</p>
          <div className="inline-actions">
            <button className="btn ghost" onClick={() => window.location.reload()}>
              Reload Snapshot
            </button>
            <button className="btn primary" onClick={() => window.open('https://github.com/Drakkar-Software/OctoBot', '_blank', 'noopener,noreferrer')}>
              Connect OctoBot Adapter
            </button>
          </div>
        </article>
      </section>
    </main>
  )
}
