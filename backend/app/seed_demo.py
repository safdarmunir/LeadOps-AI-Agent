"""Idempotent, synthetic-only portfolio demo seed.

Set DEMO_SEED_PASSWORD to a unique 12+ character local password before running.
No credential is embedded in this repository.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    FollowUpTask,
    KnowledgeDocument,
    Lead,
    LeadQualification,
    OutreachDraft,
    OutreachDraftStatus,
    User,
    UserRole,
)
from app.seed_data import seed
from app.services.knowledge_service import KnowledgeService

DEMO_USERS = (
    ("Demo Administrator", "demo.admin@leadops.example", UserRole.ADMIN),
    ("Demo Sales Agent", "demo.sales@leadops.example", UserRole.SALES_AGENT),
    ("Demo Reviewer", "demo.reviewer@leadops.example", UserRole.REVIEWER),
)


def _password() -> str:
    password = os.getenv("DEMO_SEED_PASSWORD")
    if not password or len(password.encode("utf-8")) < 12:
        raise SystemExit("Set DEMO_SEED_PASSWORD to a unique password of at least 12 bytes.")
    if len(password.encode("utf-8")) > 72:
        raise SystemExit("DEMO_SEED_PASSWORD must be at most 72 bytes.")
    return password


def seed_demo() -> dict[str, int]:
    """Create 25 synthetic leads plus a complete, approval-safe demo storyline."""
    password = _password()
    lead_count = seed()
    counts = {"leads_inserted": lead_count, "users_inserted": 0, "documents_inserted": 0}
    with SessionLocal() as database:
        users: dict[UserRole, User] = {}
        for full_name, email, role in DEMO_USERS:
            user = database.scalar(select(User).where(User.email == email))
            if not user:
                user = User(
                    full_name=full_name,
                    email=email,
                    role=role,
                    hashed_password=hash_password(password),
                )
                database.add(user)
                database.flush()
                counts["users_inserted"] += 1
            users[role] = user
        leads = list(database.scalars(select(Lead).order_by(Lead.company_name).limit(25)))
        for index, lead in enumerate(leads):
            if not lead.owner_id:
                lead.owner_id = (
                    users[UserRole.SALES_AGENT].id if index % 2 else users[UserRole.ADMIN].id
                )
        database.commit()

        admin = users[UserRole.ADMIN]
        reviewer = users[UserRole.REVIEWER]
        for index, lead in enumerate(leads[:3]):
            qualification = database.scalar(
                select(LeadQualification).where(LeadQualification.lead_id == lead.id)
            )
            if not qualification:
                database.add(
                    LeadQualification(
                        lead_id=lead.id,
                        score=88 - index * 12,
                        category=("high", "medium", "low")[min(index, 2)],
                        reasoning="Synthetic portfolio qualification result; not a real commercial assessment.",
                        recommended_next_step="Create or review an approval-gated follow-up.",
                        model_name="leadops-deterministic-mock",
                        created_by=admin.id,
                    )
                )
        if leads:
            pending = database.scalar(
                select(OutreachDraft).where(
                    OutreachDraft.lead_id == leads[0].id,
                    OutreachDraft.status == OutreachDraftStatus.PENDING_APPROVAL,
                )
            )
            if not pending:
                database.add(
                    OutreachDraft(
                        lead_id=leads[0].id,
                        channel="email",
                        subject="Synthetic approval-required revenue-cycle introduction",
                        body="This synthetic draft is for portfolio demonstration only. No email is sent.",
                        status=OutreachDraftStatus.PENDING_APPROVAL,
                        created_by=admin.id,
                    )
                )
        if len(leads) > 1:
            approved = database.scalar(
                select(OutreachDraft).where(
                    OutreachDraft.lead_id == leads[1].id,
                    OutreachDraft.status == OutreachDraftStatus.APPROVED,
                )
            )
            if not approved:
                database.add(
                    OutreachDraft(
                        lead_id=leads[1].id,
                        channel="email",
                        subject="Synthetic approved draft awaiting simulated queueing",
                        body="This draft was approved in the synthetic demo and remains safe to inspect.",
                        status=OutreachDraftStatus.APPROVED,
                        approved_by=reviewer.id,
                        approved_at=datetime.now(UTC),
                        approval_notes="Synthetic reviewer approval.",
                        created_by=admin.id,
                    )
                )
        for index, lead in enumerate(leads[:2]):
            task = database.scalar(select(FollowUpTask).where(FollowUpTask.lead_id == lead.id))
            if not task:
                database.add(
                    FollowUpTask(
                        lead_id=lead.id,
                        title=f"Synthetic follow-up for {lead.company_name}",
                        description="Review qualification context and use only approval-gated drafting.",
                        due_at=datetime.now(UTC) + timedelta(days=index + 1),
                        assigned_to=lead.owner_id,
                        created_by=admin.id,
                    )
                )
        database.commit()

        filename = "synthetic-demo-approval-playbook.txt"
        existing_document = database.scalar(
            select(KnowledgeDocument).where(KnowledgeDocument.filename == filename)
        )
        if not existing_document:
            KnowledgeService(database).upload(
                filename=filename,
                content=(
                    b"LeadOps synthetic demo policy: outreach requires reviewer or admin approval. "
                    b"Do-not-contact records must never receive outreach. All delivery is simulated."
                ),
                user_id=admin.id,
            )
            counts["documents_inserted"] += 1
    return counts


if __name__ == "__main__":
    print(f"Seeded synthetic demo: {seed_demo()}")
