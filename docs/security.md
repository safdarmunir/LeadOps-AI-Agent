# Security Controls - Phase 2

## Authentication and secrets

Passwords are hashed with bcrypt and never returned from the API. Access tokens are signed JWTs containing only a user identifier, expiry, and token type. `JWT_SECRET_KEY` is required from the environment and must never be committed. The server loads the current user and role from the database for every protected request, so a stale or fabricated role claim cannot authorize an action.

## Roles and server-side authorization

| Role | Leads | Users |
| --- | --- | --- |
| `admin` | Full create/read/update/delete | List users; change role and active status |
| `sales_agent` | Create leads assigned to self; read/update/delete only self-assigned leads | No access |
| `reviewer` | Read-only access for approval context | No access |

Public registration has no role field and rejects unexpected role input. The initial administrator is created only with the environment-driven bootstrap command. API handlers use `get_current_user` and `require_roles`; permissions are enforced on the server, including lead ownership checks.

## Audit logging

`audit_logs` records login successes/failures, role and status changes, lead create/update/delete actions, and denied requests. Events include the actor when known, action, entity, structured metadata, timestamp, and client IP when available. Direct client IP is used by default; proxy forwarding headers are read only when `TRUST_PROXY_HEADERS=true` is set for a trusted proxy deployment.

## Rate limiting

Registration and login use a thread-safe, process-local attempt limiter keyed by client IP and email. It is deliberately a development structure; production must replace it with a shared Redis-backed limiter before horizontal scaling.

## Existing workflow constraints

Only synthetic demo data is permitted. No patient data, PHI, or real medical records are in scope. Dry-run and fake-provider defaults remain in force. Future outreach will continue to require approval, opt-out/DNC validation, idempotency, rate limits, and controlled provider dispatch.

## Outreach controls - Phase 5

Outreach progresses only from `pending_approval` to `approved` or `rejected`; only an administrator or reviewer can decide. Queueing accepts only approved drafts, requires an unused idempotency key, enforces do-not-contact and rate controls, and uses the fake provider in dry-run mode. There is no real email transport in this project.

## Production hardening - Phase 9

The API exposes `/health` for process liveness and `/ready` for database-aware readiness. Every request receives an `X-Correlation-ID`; structured JSON logs include the same ID so errors can be traced without exposing a stack trace to clients. Unexpected exceptions receive a generic `500` response.

Production configuration rejects placeholder or short JWT secrets. Database connections use pre-ping and bounded pooling. OpenAI-compatible calls use configured timeouts/retries; n8n webhooks use bounded timeout and exponential-backoff retries, then fail closed without affecting the approved internal state transition.

Additional audit events cover knowledge upload/delete, call-summary creation, and follow-up status changes. Audit records are administrator-visible only. The included synthetic demo seed requires an explicit runtime password and never embeds a credential in source control.
