# Missing or Broken Items

Only items requiring work are listed. Priorities reflect impact on the LeadOps specification and safe operation.

## Critical

### Celery worker has no registered outreach task

- **Status:** BROKEN
- **Evidence:** Live worker logs show an empty `[tasks]` section even though `backend/app/workers/tasks.py` defines `send_approved_outreach`.
- **Files:** `backend/app/workers/celery_app.py`, `backend/app/workers/tasks.py`, `docker-compose.yml`.
- **Impact:** `/outreach/{draft_id}/queue` can persist `queued` state, but the worker will not consume `send_approved_outreach`; simulated delivery, retries, sent/failed audit events, and send webhooks do not execute.
- **Fix direction:** Configure Celery `include=["app.workers.tasks"]` or autodiscover tasks, rebuild, confirm task name appears in `celery inspect registered`, then add an integration test with a real worker/eager session setup.

### n8n workflow does not execute its status/Gmail branches

- **Status:** BROKEN
- **Evidence:** `n8n/leadops_outreach_approval_workflow.json` connects only `Approval Webhook -> Log Payload`; `Optional Gmail Draft` and `Backend Status` have no incoming connections.
- **Impact:** The imported workflow does not meet the required complete webhook workflow behavior.
- **Fix direction:** Connect the logging branch to the optional Gmail draft and backend status request, add a response node if appropriate, import it into n8n, and test with a local webhook payload.

## High

### ECS template omits Celery worker deployment

- **Status:** MISSING
- **Files:** `infra/aws/ecs-task-definition.json`, `.github/workflows/deploy-ecs.yml`.
- **Impact:** Even after local Celery registration is fixed, the provided ECS deployment launches only backend/frontend containers; queued outreach cannot be processed in AWS.
- **Fix direction:** Add a separate worker ECS service/task definition, or a worker container/service with appropriate Redis/network/observability configuration and deployment workflow updates.

### Outreach rate limits are not reliable production daily limits

- **Status:** PARTIALLY IMPLEMENTED
- **Files:** `backend/app/services/outreach_service.py`.
- **Impact:** Counts use draft `created_at` rather than send/queue time, are not atomic, and have no concurrency/distributed enforcement.
- **Fix direction:** Store/derive event time at queue/send, enforce with transactional database/Redis counters, and add threshold/concurrency tests.

### Idempotency is not race-safe or fully verified

- **Status:** PARTIALLY IMPLEMENTED
- **Files:** `backend/app/services/outreach_service.py`, `models/agent_records.py`.
- **Impact:** Check-then-insert can race; database unique errors are not converted to a stable idempotent response; duplicate-key behavior lacks a test.
- **Fix direction:** Catch `IntegrityError`, return/replay a stable result for the same key, and add duplicate/concurrent queue tests.

### Streamlit lead list has no pagination controls

- **Status:** PARTIALLY IMPLEMENTED
- **Files:** `frontend/app.py`.
- **Impact:** UI requests up to 100 records at offset zero and does not implement the required pagination experience.
- **Fix direction:** Track page/offset in session state, honor API `total`, and add browser/manual verification.

### Streamlit renders malformed visible text

- **Status:** BROKEN
- **Files:** `frontend/app.py`.
- **Evidence:** Lead and follow-up Markdown strings contain literal `\\n+`; character literals are mojibake (`Â·`, `â€”`).
- **Impact:** Lead rows and follow-up rows display unwanted plus signs/garbled characters.
- **Fix direction:** Correct the literal newline and Unicode text, then perform a browser screenshot/smoke test.

## Medium

### Frontend workflows are not browser-verified

- **Status:** IMPLEMENTED BUT NOT VERIFIED
- **Files:** `frontend/app.py`, `docs/frontend-smoke-test.md`.
- **Impact:** Login, role navigation, create/edit, agent chat, knowledge upload, approvals, and follow-up UI paths have no automated or recorded manual browser verification.
- **Fix direction:** Add Playwright/Streamlit smoke coverage or execute/document the manual flow for all roles.

### Knowledge API and format coverage is incomplete

- **Status:** PARTIALLY IMPLEMENTED
- **Files:** `api/routes/knowledge.py`, `tests/test_rag.py`.
- **Impact:** TXT ingestion is tested, but PDF/Markdown uploads plus list/get/delete and malformed-extraction paths are not.
- **Fix direction:** Add format-specific upload and endpoint authorization/error tests.

### RAG evaluation is static and not container-packaged

- **Status:** PARTIALLY IMPLEMENTED
- **Files:** `backend/app/rag/evaluation.py`, `ml/datasets/synthetic_rag_evaluation.jsonl`.
- **Impact:** Metrics operate on precomputed IDs rather than calling live retrieval; the dataset is outside the backend image, so the evaluation command fails there.
- **Fix direction:** Add a true retrieval evaluation runner/fixture and package or mount the evaluation dataset intentionally.

### Auth limiter is process-local

- **Status:** PARTIALLY IMPLEMENTED
- **Files:** `core/rate_limit.py`, `api/routes/auth.py`.
- **Impact:** Multiple API instances bypass the intended global limit; no limiter behavior tests.
- **Fix direction:** Use Redis-backed limits and add exhaustion/reset tests.

### External provider/webhook paths lack integration tests

- **Status:** IMPLEMENTED BUT NOT VERIFIED
- **Files:** `llm/client.py`, `integrations/n8n_client.py`.
- **Impact:** Timeout/retry code is unproven; external behavior may differ from assumptions.
- **Fix direction:** Add mocked HTTP timeout/retry tests and an opt-in integration smoke test.

### CI type checking is absent

- **Status:** MISSING
- **Files:** `.github/workflows/ci.yml`.
- **Impact:** The specification requested optional type checking; CI has no type-check job.
- **Fix direction:** Add mypy/pyright configuration and a non-blocking or enforced CI job.

## Low

### Audit coverage lacks focused tests for several events

- **Status:** IMPLEMENTED BUT NOT VERIFIED
- **Files:** knowledge/outreach/user services, `tests/`.
- **Impact:** Code logs knowledge changes, call summaries, and role changes, but focused assertions are missing.
- **Fix direction:** Add audit-event tests for each workflow action.

### Docker worker health is disabled

- **Status:** PARTIALLY IMPLEMENTED
- **Files:** `docker-compose.yml`.
- **Impact:** Worker readiness is visible only from logs, not a health status.
- **Fix direction:** After task registration is fixed, add a safe Celery/Redis worker health probe.

### Screenshot placeholders remain placeholders

- **Status:** MISSING
- **Files:** `README.md`.
- **Impact:** Portfolio README does not yet contain actual UI screenshots.
- **Fix direction:** Capture sanitized screenshots after UI verification.
