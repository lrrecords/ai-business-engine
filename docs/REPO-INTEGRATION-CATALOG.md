# Repo Integration Catalog

## Goal
Track which repositories are integrated, what role they serve, and how they connect to AI-Business-Engine.

## Legend
- Status: planned | evaluating | integrated | blocked
- Risk: low | medium | high
- Mode: read-only | propose-only | execute-with-approval

## Owner Repositories

### lrrecords/maestro-ai
- Status: planned
- Role: music AI workflows and creator tooling
- Mode: execute-with-approval
- Risk: medium
- First integration target:
  - repo health scan
  - open issue triage
  - docs and build stabilization

### lrrecords/artist-pages
- Status: planned
- Role: artist landing pages, client acquisition surface
- Mode: execute-with-approval
- Risk: medium
- First integration target:
  - SEO checklist automation
  - uptime and broken-link checks
  - release workflow hardening

## External Repositories

### freqtrade/freqtrade
- Status: evaluating
- Role: strategy research framework
- Mode: propose-only
- Risk: high
- Notes: keep paper/sim mode only until governance complete.

### OpenTraderInc/opentrader
- Status: evaluating
- Role: trading platform capabilities
- Mode: propose-only
- Risk: high
- Notes: no auto-capital movement.

### (candidate) agent-cli
- Status: evaluating
- Role: command-line agent execution
- Mode: execute-with-approval
- Risk: medium

### Drakkar-Software/OctoBot
- Status: evaluating
- Role: bot orchestration for market monitoring
- Mode: propose-only
- Risk: high

### mehdihadeli/open-design
- Status: evaluating
- Role: architecture/reference patterns
- Mode: read-only
- Risk: low

### (candidate) blackbox_node
- Status: evaluating
- Role: node-based automation utility
- Mode: read-only
- Risk: medium

### (list) awesome-systematic-trading
- Status: evaluating
- Role: source list for strategy research
- Mode: read-only
- Risk: low

## Admission Criteria for Any New Repo
1. Clear role in platform architecture.
2. License and maintenance status checked.
3. Security scan complete.
4. Adapter contract drafted.
5. Approval-gated execution path defined.

## Offboarding Criteria
- Unmaintained dependencies
- Security incidents without resolution
- No measurable contribution to platform outcomes

## Next 3 Integrations
1. maestro-ai
2. artist-pages
3. one code agent (mini-swe-agent path)
