# LeadOps AI Agent demo script

This is a synthetic-only portfolio demo. Do not enter real contacts, patient data, PHI, or production credentials.

## Prepare the demo

```powershell
docker compose up --build
docker compose exec backend alembic upgrade head
docker compose exec -e DEMO_SEED_PASSWORD="choose-a-unique-12-plus-character-password" backend python -m app.seed_demo
```

Synthetic accounts are created as `demo.admin@leadops.example`, `demo.sales@leadops.example`, and `demo.reviewer@leadops.example`, all using the one runtime-only password you supplied. Open `http://localhost:8501`.

## Walkthrough

1. Sign in as the demo administrator and open **Leads**. Show search, filtering, and the 25 synthetic medical-billing lead records.
2. Create a synthetic lead, open it, and select **Run controlled qualification**. Show the structured score/category/reasoning result.
3. Open **Knowledge Base**, search the seeded approval playbook, and point out the filename/chunk citations. The answer is grounded in returned chunks.
4. In the lead detail view, create an outreach draft. Show its `pending_approval` status and explain that no provider or agent can send it directly.
5. Sign in as the reviewer, open **Outreach Approvals**, inspect the draft, and approve it. Return to an admin or assigned sales-agent session to queue the approved draft.
6. Explain that Celery invokes only the fake provider in dry-run mode; inspect the draft status and its audit event rather than claiming a real email was sent.
7. Create a follow-up task, mark it completed, and show the resulting state plus audit record.
8. As administrator, open **Audit Logs** to show login, qualification/tool execution, approval, queue, follow-up, and access-denied events.

The reviewer can inspect and approve/reject context but cannot edit leads, complete follow-ups, or queue delivery. Sales agents see only their assigned leads and follow-ups. These controls are enforced server-side, not merely hidden in the UI.
