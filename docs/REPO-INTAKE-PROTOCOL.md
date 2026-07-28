# Repo Intake Protocol (Ongoing)

## Objective
Enable AI-Business-Engine to integrate any repository at any time with consistent safety, quality, and approval controls.

## Intake Pipeline
1. Add candidate repo to the integration catalog.
2. Run metadata and license check.
3. Run automated triage script.
4. Assign integration mode:
   - read-only
   - propose-only
   - execute-with-approval
5. Create adapter issue using template.
6. Require approval before any state-changing automation.

## Decision Matrix
- Integrate now:
  - clear business fit
  - active project
  - acceptable license
  - low/medium operational risk
- Watchlist:
  - promising but uncertain maturity or maintenance
- Discard for now:
  - unclear licensing, low maintenance, or high risk with low maturity

## Required Artifacts per New Repo
- Catalog entry
- Risk/mode classification
- Adapter contract or rationale for read-only
- Rollback and blast-radius note

## Automation Hooks
- `scripts/github-starred-sync.ps1` refreshes candidate inventory.
- `scripts/repo-triage.ps1` generates triage decisions.
- Approval Gateway must gate push/deploy/spend actions.

## Cadence
- Daily: review pending approvals and failed jobs.
- Weekly: run triage refresh and promote top candidates.
- Monthly: retire low-value integrations and rotate secrets.
