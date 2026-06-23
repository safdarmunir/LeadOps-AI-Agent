# API Reference - Phase 2

Base URL: `http://localhost:8000`. All records remain synthetic demonstration data.

## Authentication

Public registration always creates a `sales_agent`; the request schema rejects any role field. Use the trusted bootstrap command to create the first administrator after migrations:

```bash
docker compose exec -e BOOTSTRAP_ADMIN_EMAIL=admin@example.test -e BOOTSTRAP_ADMIN_PASSWORD=change-this-now backend python -m app.bootstrap_admin
```

```http
POST /auth/login
Content-Type: application/json

{"email":"admin@example.test","password":"change-this-now"}
```

```json
{"access_token":"<jwt>","token_type":"bearer"}
```

Use the token on protected endpoints:

```http
Authorization: Bearer <jwt>
GET /auth/me
```

Authentication endpoints use a process-local rate limiter in Phase 2. Production deployment must replace it with a shared Redis-backed implementation.

## Lead endpoints

```http
POST /leads
GET /leads?status=qualified&industry=medical&location=austin&search=northwind&limit=20&offset=0
GET /leads/{lead_id}
PATCH /leads/{lead_id}
DELETE /leads/{lead_id}
```

Every lead request needs a bearer token. Sales agents are automatically scoped to leads assigned to them; reviewers can read but cannot create, update, or delete; administrators have full access.

## User administration

Administrator only:

```http
GET /users
PATCH /users/{user_id}/role
PATCH /users/{user_id}/status
```

Example role change payload:

```json
{"role":"reviewer"}
```

## Audit events

The API records login outcomes, access denials, user role/status changes, and lead create/update/delete events with actor, entity, timestamp, and available client IP address. Audit-log query endpoints are deferred.

## Controlled agent

All agent actions require a bearer token.

```http
POST /agent/chat
Authorization: Bearer <jwt>
Content-Type: application/json

{
  "user_query": "draft outreach for this lead",
  "lead_id": "<lead-uuid>"
}
```

Example response:

```json
{
  "final_response": "Created an outreach draft in pending approval. No email was sent.",
  "tool_results": [
    {
      "lead_id": "<lead-uuid>",
      "channel": "email",
      "subject": "A question about revenue-cycle support",
      "status": "pending_approval",
      "fallback_used": true
    }
  ],
  "pending_approval_required": true,
  "allowed_tools": ["create_outreach_draft", "get_lead_details"],
  "fallback_used": true
}
```

The agent has no email-sending tool. Requests to send or deliver outreach are blocked and logged. A reviewer can inspect context and pending drafts but cannot create or edit drafts.

Direct qualification is available to admins and sales agents:

```http
POST /leads/{lead_id}/qualify
Authorization: Bearer <jwt>
```

`LLM_PROVIDER=mock` is the default deterministic mode. An OpenAI-compatible provider uses `LLM_PROVIDER`, `LLM_MODEL`, `OPENAI_API_KEY`, optional `LLM_BASE_URL`, and `LLM_TEMPERATURE`; invalid provider responses fall back to deterministic structured output.

## Knowledge base and RAG

Administrators can upload PDF, TXT, and Markdown files:

```http
POST /knowledge/upload
Authorization: Bearer <admin-jwt>
Content-Type: multipart/form-data

file=@approval-guide.txt
```

All authenticated users can list, inspect, and search indexed documents. Administrators can delete documents.

```http
GET /knowledge/documents
GET /knowledge/documents/{document_id}
DELETE /knowledge/documents/{document_id}

POST /knowledge/search
Authorization: Bearer <jwt>
Content-Type: application/json

{"query":"What approval is required before outreach?","top_k":5,"source_type":"txt"}
```

Search responses contain matching chunks, similarity scores, source metadata, and citations in the form `filename#chunk-index`. The agent selects `search_knowledge_base` for knowledge/document/policy questions and returns the same verified citation set.

## Outreach approval workflow

```http
POST /leads/{lead_id}/outreach/draft
GET /outreach/pending
POST /outreach/{draft_id}/approve
POST /outreach/{draft_id}/reject
POST /outreach/{draft_id}/queue
```

Approve/reject requires `admin` or `reviewer`. Queueing requires an approved draft and body `{"idempotency_key":"unique-key"}`. Delivery is performed only by the Celery task through the fake provider.

Draft creation, follow-up creation, and call-summary capture are lead-scoped:

```http
POST /leads/{lead_id}/outreach/draft
POST /leads/{lead_id}/followups
GET /followups
POST /leads/{lead_id}/call-summary
```

The draft body requires `subject` and `body`. A follow-up accepts `title`, `description`, optional `due_at`, and optional `assigned_to`. A call summary accepts `call_date`, `summary`, optional `duration_seconds`, `transcript`, `objections`, `sentiment`, and `next_step`. Sales agents may access only records attached to their assigned leads; reviewers retain read/approval-only access.

The Streamlit lead-detail page uses these read endpoints, which apply the same lead authorization checks:

```http
GET /leads/{lead_id}/qualifications
GET /leads/{lead_id}/outreach
GET /leads/{lead_id}/call-summaries
PATCH /followups/{task_id}
GET /audit-logs                 # admin only
```

`PATCH /followups/{task_id}` accepts `{"status":"completed"}`. Audit logs are limited to administrators and return the most recent events.

## Local operational commands

```bash
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.seed_data
docker compose run --rm backend pytest
docker compose exec celery_worker celery -A app.workers.celery_app:celery_app worker --loglevel=INFO
```
