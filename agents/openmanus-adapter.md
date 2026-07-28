# OpenManus Adapter Contract

## Purpose
Use OpenManus as the general operations agent for research, browsing, planning, and multi-step task execution.

## Ownership
- Control plane: n8n
- Execution plane: OpenManus service
- Safety gate: Approval Gateway

## API Surface

### POST /task
Submit a task to OpenManus.

Request body:
- task_id (string, required)
- project_id (string, required)
- objective (string, required)
- context (object, optional)
- constraints (array of strings, optional)
- tools_allowed (array of strings, required)
- budget_limits (object, optional)
- timeout_seconds (number, required)
- callbacks (object, optional)

Response body:
- accepted (boolean)
- task_id (string)
- run_id (string)
- queue_position (number)

### GET /task/{task_id}
Fetch current task status.

Response body:
- task_id (string)
- status (queued|running|waiting_approval|completed|failed|cancelled)
- progress (number 0-100)
- summary (string)
- artifacts (array)
- risk_flags (array)
- next_action (string)

### POST /task/{task_id}/approve
Allow OpenManus to continue after human approval.

Request body:
- approval_id (string, required)
- approved_by (string, required)
- approved_at (string, ISO8601)

### POST /task/{task_id}/cancel
Cancel running task.

## Required Safety Rules
- OpenManus cannot push, deploy, trade, purchase, or send client-facing messages without approval token.
- OpenManus must emit a rollback note for any state-changing action.
- OpenManus must report external URLs it touched and commands it executed.

## n8n Integration Steps
1. Use HTTP Request node to POST /task.
2. Poll GET /task/{task_id} every 30-60 seconds.
3. If status=waiting_approval, route to Approval Gateway.
4. After approved, call POST /task/{task_id}/approve.
5. Store final summary in operations log.

## Suggested Task Types
- market_research
- competitor_landscape
- outreach_plan_draft
- process_automation_plan
- repo_discovery

## Failure Handling
- Retry network errors up to 3 times.
- Escalate repeated failures to incident issue template.
- Never auto-retry actions that move money or modify production.
