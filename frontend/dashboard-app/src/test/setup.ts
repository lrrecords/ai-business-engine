import '@testing-library/jest-dom/vitest'
import { afterEach, vi } from 'vitest'
import { cleanup } from '@testing-library/react'

afterEach(() => {
  cleanup()
})

const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
  const url = String(input)

  if (url.includes('/health')) {
    return new Response(JSON.stringify({ status: 'ok' }), { status: 200 })
  }

  if (url.includes('/api/approvals')) {
    return new Response(JSON.stringify({ count: 0, items: [] }), { status: 200 })
  }

  if (url.includes('/api/escalations')) {
    return new Response(JSON.stringify({ count: 0, items: [] }), { status: 200 })
  }

  if (url.includes('/data/repo-triage-summary.json')) {
    return new Response(
      JSON.stringify({
        generatedAt: '2026-07-28T18:46:48Z',
        totalAnalyzed: 100,
        integrateNow: 27,
        watchlist: 62,
        discardForNow: 11,
      }),
      { status: 200 },
    )
  }

  if (url.includes('/data/workflow-health-summary.json')) {
    return new Response(
      JSON.stringify({
        generatedAt: '2026-07-28T19:10:00Z',
        successRate: 93.4,
        timedOut24h: 2,
        openIncidents: 1,
        activeFlows: 4,
      }),
      { status: 200 },
    )
  }

  return new Response(JSON.stringify({}), { status: 200 })
})

vi.stubGlobal('fetch', fetchMock)
