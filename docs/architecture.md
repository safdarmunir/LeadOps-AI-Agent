# Architecture

```text
Browser
  |
  v
Streamlit frontend (port 8501)
  |
  | protected HTTP API with correlation IDs
  v
FastAPI backend (port 8000) ---- PostgreSQL 16 + pgvector
  |                                  |
  |                                  +-- Phase 1 users and leads; future RAG embeddings
  v
Redis -------------------------- Celery worker (simulated outreach only)
```

## Controlled agent flow - Phase 3

```text
Authenticated user
  -> validate_user (database role)
  -> classify_intent
  -> select_tool
  -> execute_tool (server-side policy check + ToolExecutionLog)
  -> validate_tool_output
  -> create_approval_request (outreach only)
  -> return_response
```

`AgentState` carries `user_id`, `role`, `user_query`, optional `lead_id`, conversation messages, role-allowed tools, tool results, approval state, and the final response. LangGraph executes this sequence when installed; a deterministic sequential implementation preserves the same controls in lightweight test environments.

The agent has no sending integration or sending tool. `create_outreach_draft` is the furthest allowed action and persists every draft as `pending_approval`. Tool calls are database-backed and create `ToolExecutionLog` records.

## RAG ingestion and retrieval - Phase 4

```text
Admin upload (PDF/TXT/MD)
  -> local storage provider
  -> safe extraction + text cleaning
  -> configurable overlapping chunks + metadata
  -> deterministic/external embedding provider
  -> PostgreSQL pgvector KnowledgeChunk records
  -> filtered top-K cosine similarity retrieval
  -> grounded excerpts with filename#chunk citations
```

The `search_knowledge_base` agent tool uses the same retrieval service as `/knowledge/search`. Citations are created only from returned chunk metadata; no generative component supplies citation strings.

| Role | Agent tools |
| --- | --- |
| `admin` | Search/detail, qualify, create draft, create follow-up, list pending approvals |
| `sales_agent` | Search/detail for assigned leads, qualify, create draft, create follow-up |
| `reviewer` | Search/detail for approval context, list pending approvals |

## Current data flow

1. The Streamlit starter page requests `GET /health` from the FastAPI service.
2. The lead API uses thin routes, a `LeadService`, a `LeadRepository`, and SQLAlchemy sessions.
3. Alembic creates PostgreSQL `users` and `leads` tables and enables the `vector` extension for a later RAG phase.
4. Tests use an isolated in-memory SQLite database through dependency overrides; local Compose uses PostgreSQL.
5. Agent tool execution records, qualifications, approval-gated outreach drafts, and follow-up tasks persist through PostgreSQL migrations.
6. Knowledge documents and vector chunks persist through pgvector; tests substitute JSON embeddings on SQLite without changing retrieval behavior.

## Controlled delivery flow

```text
Authorized user -> controlled agent/service -> draft -> reviewer/admin approval
-> policy checks (DNC, opt-out, rate limit, idempotency, dry run) -> sandbox provider
```

An agent will never be given a direct, unrestricted sending capability.

## Reliability and deployment

`/health` is process liveness; `/ready` also checks database connectivity. Request middleware assigns an `X-Correlation-ID`, emits structured JSON logs, and returns a generic response for unexpected errors. Docker health checks use those endpoints. Optional n8n webhook delivery has bounded timeout/retry behavior.

GitHub Actions validates source, tests, frontend dependencies, Compose, and images. ECS deployment repeats the quality gate, assumes AWS via OIDC, renders immutable SHA-tagged ECR images into the task definition, and waits for service stability. See [ci-cd.md](ci-cd.md).
