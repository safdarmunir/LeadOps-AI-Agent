# LeadOps AI Agent

LeadOps AI Agent is a portfolio-grade, controlled B2B lead-operations platform for synthetic medical-billing/RCM leads. It combines FastAPI, PostgreSQL/pgvector, LangGraph-style controlled tools, approval-gated outreach, RAG, Celery, Streamlit, optional QLoRA tooling, and an AWS-ready CI/CD path.

It is deliberately not an autonomous outreach system: agents cannot send email, every outreach item begins as a draft, approval is server-enforced, delivery is simulated by default, and all demo data is synthetic.

## Architecture

```mermaid
flowchart LR
    UI["Streamlit role-aware UI"] --> API["FastAPI API"]
    API --> DB["PostgreSQL + pgvector"]
    API --> Redis["Redis"]
    API --> Graph["Controlled LangGraph agent"]
    Graph --> RAG["Grounded retrieval"]
    API --> Queue["Celery queue"]
    Queue --> Fake["Fake email provider"]
    API --> N8N["Optional n8n webhooks"]
    CI["GitHub Actions OIDC"] --> ECR["ECR images"] --> ECS["ECS Fargate"]
```

## Features

- JWT authentication with bcrypt password hashing and database-backed RBAC.
- Lead CRUD, ownership enforcement, filtering, pagination, audit records, and synthetic seed data.
- Controlled agent tools with strict Pydantic output schemas, role allowlists, tool-execution logs, deterministic mock mode, and approval-required drafts.
- pgvector RAG for PDF, TXT, and Markdown; chunk metadata, filtered retrieval, and source-grounded citations.
- Approval workflow with DNC enforcement, idempotency, per-user/per-lead rate controls, Celery retries, fake-email delivery, and optional n8n events.
- Streamlit workspace for leads, AI assistant, knowledge, approvals, follow-ups, and admin audit logs.
- Optional synthetic QLoRA module that is excluded from normal backend dependencies and startup.
- GitHub Actions CI plus OIDC-based ECR/ECS deployment configuration.

## Stack

| Layer | Technology |
| --- | --- |
| API | FastAPI, Pydantic, SQLAlchemy 2.x, Alembic |
| Data | PostgreSQL 16, pgvector, Redis |
| AI | Controlled LangGraph flow, OpenAI-compatible abstraction, deterministic mock, optional LoRA adapter |
| Retrieval | Local development storage, PDF extraction, configurable chunking, pgvector similarity search |
| Background work | Celery, fake email provider, n8n webhook abstraction |
| Frontend | Streamlit |
| Delivery | Docker Compose, GitHub Actions, AWS ECR/ECS OIDC templates |

## Local setup

Prerequisites: Docker Desktop with Compose. Python 3.12+ is useful for running checks outside containers.

```powershell
Copy-Item .env.example .env
docker compose up --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.seed_data
```

Open:

- API health: `http://localhost:8000/health`
- API readiness: `http://localhost:8000/ready`
- Streamlit: `http://localhost:8501`

Create the first admin without committing a password:

```powershell
docker compose exec -e BOOTSTRAP_ADMIN_EMAIL="admin@example.test" -e BOOTSTRAP_ADMIN_PASSWORD="choose-a-unique-12-plus-character-password" backend python -m app.bootstrap_admin
```

## Comprehensive demo data

Create a complete synthetic portfolio demo—three role accounts, 25 leads, qualification results, approval states, follow-ups, and a knowledge document—with a runtime-only password:

```powershell
docker compose exec -e DEMO_SEED_PASSWORD="choose-a-unique-12-plus-character-password" backend python -m app.seed_demo
```

Use `demo.admin@leadops.example`, `demo.sales@leadops.example`, or `demo.reviewer@leadops.example` with that supplied password. See [docs/demo-script.md](docs/demo-script.md) for the walkthrough.

## Docker

```powershell
docker compose --env-file .env.example -f docker-compose.yml config --quiet
docker compose up --build
docker compose logs -f backend celery-worker frontend
docker compose down
```

Backend and frontend images include health checks. Compose uses `/ready` for backend dependency-aware health and Streamlit's internal health endpoint for the frontend.

## Testing and quality

```powershell
.\.verify-venv\Scripts\python.exe -m pytest -q --basetemp .pytest-tmp-final backend/tests ml/tests
.\.verify-venv\Scripts\python.exe -m ruff check backend frontend ml
.\.verify-venv\Scripts\python.exe -m ruff format --check backend frontend ml
cd backend; ..\.verify-venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head --sql
```

The frontend manual smoke flow is in [docs/frontend-smoke-test.md](docs/frontend-smoke-test.md); final hardening evidence is in [docs/final-quality-report.md](docs/final-quality-report.md).

Latest local verification: **33 tests passed**; Ruff, formatting, offline Alembic SQL, workflow YAML, AWS template JSON, and Compose configuration checks passed.

## CI/CD and AWS

CI runs backend lint/tests, frontend dependency validation, Compose validation, and Docker builds on pull requests and `main`. The ECS workflow re-runs the quality gate before deployment, assumes AWS through GitHub OIDC, pushes immutable SHA-tagged backend/frontend images to separate ECR repositories, renders the ECS task definition, and waits for stability.

See [docs/ci-cd.md](docs/ci-cd.md) and [infra/aws/deployment-checklist.md](infra/aws/deployment-checklist.md). Never configure long-lived `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY`.

## Optional QLoRA module

The GPU-only module uses synthetic JSONL data for qualification/call-summary formatting. It is not installed by `backend/requirements.txt`, never activates automatically, and does not replace RAG for factual grounding.

```powershell
python -m pip install -r requirements-gpu.txt
$env:BASE_MODEL_ID = "your-compatible-base-model-id"
python ml/scripts/validate_dataset.py ml/datasets/synthetic_lead_qualification.jsonl --kind qualification
python ml/train_qlora.py --config ml/configs/qlora_training.yaml
```

Read [docs/fine-tuning.md](docs/fine-tuning.md) before training.

## Security principles

- Synthetic data only; no PHI, real customer data, or real contact lists.
- Passwords are bcrypt-hashed; JWTs are signed and roles are loaded from the database for each request.
- Elevated roles cannot be selected during public registration.
- Lead, draft, activity, and follow-up ownership rules are checked server-side.
- DNC, approval state, idempotency, and rate-limit checks occur before simulated queueing.
- Structured logs include correlation IDs; audit logs record security and workflow actions.
- Production rejects placeholder/short JWT secrets, injects runtime secrets from AWS, and uses OIDC for deployments.

## Screenshots

Add screenshots after launching the stack:

- `docs/screenshots/login-placeholder.png` — secure login.
- `docs/screenshots/leads-placeholder.png` — filtered lead workspace.
- `docs/screenshots/assistant-placeholder.png` — controlled structured agent result.
- `docs/screenshots/approvals-placeholder.png` — approval queue.

## Portfolio description

Built a secure, human-in-the-loop AI lead-operations platform that combines FastAPI, PostgreSQL/pgvector RAG, controlled LangGraph tooling, RBAC, audit logging, approval-gated outreach, Celery, Streamlit, optional QLoRA experimentation, and OIDC-based ECS delivery. The system makes automation observable and reversible: AI can retrieve, qualify, summarize, and draft, but it cannot send outreach directly.

## Resume bullets

- Built a FastAPI + SQLAlchemy lead-operations platform with PostgreSQL/pgvector, Alembic migrations, JWT RBAC, audit logging, ownership checks, and Pydantic validation.
- Designed a controlled LangGraph-style agent with role-scoped tools, deterministic fallback behavior, structured output validation, tool-execution logs, and enforced approval boundaries.
- Implemented RAG ingestion/retrieval for PDF, TXT, and Markdown with chunk metadata, pgvector search, grounded source citations, and retrieval evaluation metrics.
- Delivered a Streamlit operations UI, Celery-backed simulated outreach workflow, n8n webhook abstraction, optional QLoRA experimentation, and GitHub OIDC ECR/ECS deployment automation.

## Interview explanation

**Architecture:** Routes stay thin; services enforce business rules; repositories isolate persistence. PostgreSQL owns transactional data, Redis backs Celery, and Streamlit calls only protected APIs.

**RAG:** Documents are safely extracted, cleaned, chunked with overlap, embedded, and stored in pgvector. Retrieval metadata is returned with chunks and citations are generated only from those chunks.

**LangGraph:** The graph validates users, classifies intent, selects role-allowed tools, validates structured output, marks approval needs, and logs execution. It has no sending tool.

**RBAC:** JWT identifies the account, but the server reads current user/role from the database every request. Sales agents are limited to assigned leads; reviewers are read-only except approval decisions; admins manage all data/users.

**Approval flow:** Drafts start `pending_approval`; reviewer/admin approval is required; only admin/assigned sales can queue; DNC, idempotency, and rate checks occur before fake delivery.

**QLoRA:** It is deliberately optional. Synthetic data trains adapter behavior/formatting only, while RAG remains the source for current factual context and citations.

**CI/CD:** CI validates code and images. Deployment repeats quality checks, uses GitHub OIDC rather than static keys, tags ECR images with immutable SHAs, renders an ECS task definition, and waits for stable service health.

## Known future improvements

- Replace process-local authentication limiting with Redis-backed distributed rate limiting.
- Move local knowledge uploads to encrypted object storage with lifecycle management.
- Add a real email provider only after compliance review, consent evidence, deliverability safeguards, and production approval governance.
- Add OpenTelemetry traces/metrics, alerting dashboards, dependency health probes, and load tests.
- Add a separately governed, representative evaluation set before making any model-quality claims beyond synthetic tests.
