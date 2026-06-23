# Final quality report

## Controls reviewed

| Area | Result |
| --- | --- |
| Authentication and role checks | JWTs are server-validated; roles are database-backed; registration cannot choose an elevated role. |
| Lead/data authorization | Sales-agent ownership checks apply to lead, draft, activity, and follow-up paths; reviewers remain read-only except approval decisions. |
| Outreach safety | No sending tool exists; drafts begin pending approval; DNC, idempotency, rate limits, and fake-provider dry-run controls are enforced. |
| Validation | Pydantic schemas constrain API inputs, including follow-up state values and structured agent output. |
| Auditability | Login, access denial, lead changes, tool execution, outreach transitions, knowledge changes, call summaries, and follow-up state changes are recorded. |
| Secrets | No credentials are committed; production rejects placeholder/short JWT secrets; AWS deployment uses OIDC and runtime secret injection. |
| Reliability | `/health` and database-aware `/ready`, Docker health checks, database pool pre-ping, request correlation IDs, structured logs, and bounded/retried n8n calls are present. |

## Verification evidence

Latest local verification (2026-06-22): **33 passed**. Ruff lint and formatting, offline Alembic SQL generation through revision `20260622_0005`, AWS-template JSON, GitHub-workflow YAML, and Docker Compose configuration validation passed. The test environment reports third-party FastAPI/LangGraph deprecation warnings and a Windows pytest cache permission warning; neither is a test failure.

Run from the repository root:

```powershell
.\.verify-venv\Scripts\python.exe -m pytest -q --basetemp .pytest-tmp-final backend/tests ml/tests
.\.verify-venv\Scripts\python.exe -m ruff check backend frontend ml
.\.verify-venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head --sql
docker compose --env-file .env.example -f docker-compose.yml config --quiet
```

The local Docker engine must be started separately to build/run containers or perform browser smoke checks.

## Remaining deliberate limits

- Auth rate limiting is process-local; use a shared Redis-backed limiter before multi-instance production deployment.
- The fake provider is deliberately the only mail transport. A real provider needs a separate approved security/compliance review.
- Local knowledge storage is development-only; production should use encrypted object storage with lifecycle and access policies.
- The synthetic QLoRA module does not demonstrate real-world model quality or training governance.
