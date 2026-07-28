# Architecture

## Week 1 Components
1. Approval State API
2. Approval Ingest and Dispatch
3. Telegram Decision Handler
4. WhatsApp Decision Handler
5. Approval Expiry Sweeper

## Data Flow
1. Agent submits approval request.
2. Intake validates secrets and request schema.
3. Request stored with pending state and expiry.
4. Prompt sent to Telegram and WhatsApp.
5. Owner approves or rejects.
6. Decision handler validates sender and payload.
7. State transitions recorded.
8. Notifications emitted.
9. Sweeper expires stale pending requests.

## Reliability Rules
- Terminal states are immutable
- Duplicate decisions ignored
- Unauthorized senders blocked
- Expiry is automatic and deterministic
