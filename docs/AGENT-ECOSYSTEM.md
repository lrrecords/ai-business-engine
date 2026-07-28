# Agent Ecosystem Plan

## Goal
Build a practical "super-agent" stack by integrating best-in-class open-source agents while preserving a single control plane and approval safety.

## Design Constraint
Do not merge repos into one codebase first. Start with composition:
- each agent runs as a service
- n8n orchestrates them via HTTP/webhooks
- Approval Gateway remains the safety boundary

## Candidate Agent Roles
1. OpenManus-style general operator
- browser automation
- multi-step execution
- research + synthesis

2. mini-swe-agent style code executor
- repo-level diagnosis
- issue fixing
- test/build loop

3. Local LLM inference helper
- low-cost drafting
- summarization
- offline analysis

## Integration Pattern (Recommended)
- n8n is command bus
- each agent has a narrow API contract
- approvals required before:
  - pushing code
  - opening PRs
  - deploying
  - spending money

## API Contract Template
- POST /task
  - task_id
  - repo_url
  - objective
  - constraints
  - timeout
- GET /task/{task_id}
  - status
  - logs
  - artifacts
  - proposed next action

## Repo Ops Capability Roadmap
Phase 1
- scan selected repos
- produce health report per repo

Phase 2
- open issue and branch plans
- propose safe patches

Phase 3
- execute fix/test cycles in sandbox
- request owner approval for PR creation

Phase 4
- release automation with owner gates

## Hardware Upgrade Guidance (Local LLM)
Priority order:
1. GPU VRAM
2. System RAM
3. NVMe speed/capacity
4. CPU cores

Practical target for local agent workloads:
- 16GB+ VRAM preferred
- 64GB system RAM recommended
- 2TB NVMe for model cache and artifacts

## Safety Rules
- Never run untrusted code with full host access
- Use per-agent sandboxes/containers
- Isolate secrets from agent runtime
- Require approvals for external side effects
