# Repo Ops Runbook

## Purpose
Standardize how AI-Business-Engine agents analyze, improve, and operate repositories safely.

## Scope
- Owner repos
- selected external repos
- starred repo candidates

## Workflow

### Stage 1: Intake
1. Record repo in Integration Catalog.
2. Classify role, risk, and mode.
3. Assign primary agent adapter.

### Stage 2: Recon
1. Collect repo metadata (language, build system, activity).
2. Run baseline checks:
   - lint/build/test
   - dependency status
   - open issue count
3. Produce short health summary.

### Stage 3: Plan
1. Generate top 3 improvements.
2. Mark each as:
   - safe auto
   - approval required
   - blocked
3. Route approval-required actions to Approval Gateway.

### Stage 4: Execute
1. Run code agent in sandbox branch.
2. Collect diff + test evidence.
3. Request approval for PR creation.

### Stage 5: Handover
1. Save summary in HANDOVER.md addendum or issue.
2. Update catalog status.
3. Queue next iteration.

## Guardrails
- No direct pushes to protected branches.
- No production deployment from agent worker.
- No fund transfer or trading execution without explicit approval.

## Daily Cadence (10-20 min)
1. Review pending approvals.
2. Review failed repo jobs.
3. Approve only with rollback and tests attached.
4. Capture one improvement task.

## Weekly Cadence
1. Review top blocked repos.
2. Re-prioritize integrations by business impact.
3. Retire low-value automation candidates.
