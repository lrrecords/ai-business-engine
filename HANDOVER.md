# Handover

## Mission
Operate and improve a human-approved AI business engine that automates execution while preserving owner control for legal, financial, and high-risk actions.

## Current System
- n8n is the orchestration layer
- Approval request endpoint accepts high-risk actions
- Telegram and WhatsApp dispatch approval prompts
- Decision handlers update central approval state
- Scheduler expires stale requests
- Audit events track all transitions

## Approval States
- pending
- approved
- rejected
- expired
- executed
- failed

## Required Controls
- Shared secret validation for approval intake
- Whitelist checks for decision channels
- Idempotency for duplicate decisions
- Expiry handling for stale approvals
- Full audit history retained

## Required Secrets
- Approval shared secret
- HMAC secret
- Telegram bot token
- Twilio credentials

## Owner Profile
- Wants low business screen time
- Approves from phone
- Prioritizes family, garden, and music
- Expects automation to remove repetitive tasks

## Non-Negotiables
- Never execute high-risk actions without explicit owner approval
- Never bypass whitelist validation
- Never mutate or erase historical audit events
- Never run live trading automation without owner decision gates

## Next Priorities
1. Research Agent
2. Daily Digest
3. Offer Validation
4. Revenue Dashboard
5. Safe investment sandbox mode only

## Incident Protocol
1. Pause affected workflow
2. Notify owner with concise summary
3. Provide rollback option
4. Log incident and root cause
5. Resume only after validation
