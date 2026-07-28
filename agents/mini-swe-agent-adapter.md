# mini-swe-agent Adapter Contract

## Purpose
Use mini-swe-agent as the code-focused worker for repository diagnostics, bug fixing, testing, and patch proposal.

## Ownership
- Control plane: n8n
- Execution plane: mini-swe-agent service
- Safety gate: Approval Gateway

## API Surface

### POST /jobs
Submit a code job.

Request body:
- job_id (string, required)
- repo_url (string, required)
- branch (string, optional)
- objective (string, required)
- constraints (array of strings, optional)
- test_command (string, optional)
- build_command (string, optional)
- timeout_seconds (number, required)

Response body:
- accepted (boolean)
- job_id (string)
- run_id (string)

### GET /jobs/{job_id}
Fetch job status.

Response body:
- job_id (string)
- status (queued|running|needs_review|completed|failed|cancelled)
- findings (array)
- changed_files (array)
- patch_summary (string)
- test_results (object)
- next_action (string)

### POST /jobs/{job_id}/promote
Promote accepted patch to PR step.

Request body:
- approval_id (string)
- target_branch (string)

### POST /jobs/{job_id}/cancel
Cancel running job.

## Required Safety Rules
- mini-swe-agent cannot auto-merge PRs.
- mini-swe-agent cannot deploy to production.
- All PR creation and branch promotion requires approval token.
- Test output must be attached before requesting approval.

## n8n Integration Steps
1. Submit code job with POST /jobs.
2. Poll GET /jobs/{job_id}.
3. If status=needs_review, summarize findings and send approval prompt.
4. On approve, call POST /jobs/{job_id}/promote.
5. Log PR URL and test evidence.

## Suggested Job Types
- fix_ci_break
- resolve_open_issue
- dependency_update
- security_patch
- refactor_with_tests

## Failure Handling
- Capture stderr logs as artifact.
- Open incident issue for repeated failures.
- Stop automation if repo has protected branch rule conflicts.
