import uuid
from datetime import UTC, datetime

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.integrations.fake_email_provider import FakeEmailProvider
from app.integrations.n8n_client import N8nWebhookClient
from app.models import Lead, OutreachDraft, OutreachDraftStatus
from app.services.audit_service import AuditService
from app.workers.celery_app import celery_app


@celery_app.task(bind=True, autoretry_for=(RuntimeError,), retry_backoff=True, max_retries=3)
def send_approved_outreach(self, draft_id: str) -> str:
    with SessionLocal() as database:
        draft = database.get(OutreachDraft, uuid.UUID(draft_id))
        if not draft or draft.status != OutreachDraftStatus.QUEUED:
            return "skipped"
        lead = database.get(Lead, draft.lead_id)
        if not lead or lead.is_do_not_contact or lead.status.value == "do_not_contact":
            draft.status = OutreachDraftStatus.BLOCKED
            database.commit()
            AuditService(database).log(
                user_id=draft.approved_by,
                action="outreach.blocked",
                entity_type="outreach_draft",
                entity_id=draft.id,
                commit=True,
            )
            return "blocked"
        settings = get_settings()
        try:
            result = FakeEmailProvider(settings.fake_email_simulate_failure).send(
                recipient=lead.email,
                subject=draft.subject,
                body=draft.body,
                dry_run=settings.dry_run_mode,
            )
            draft.status = OutreachDraftStatus.SENT
            draft.sent_at, draft.provider_message_id = datetime.now(UTC), result.message_id
            database.commit()
            AuditService(database).log(
                user_id=draft.approved_by,
                action="outreach.sent",
                entity_type="outreach_draft",
                entity_id=draft.id,
                metadata={"simulated": result.simulated},
                commit=True,
            )
            N8nWebhookClient().emit(
                "outreach_sent", {"draft_id": str(draft.id), "simulated": result.simulated}
            )
            return result.message_id
        except RuntimeError:
            draft.status = OutreachDraftStatus.FAILED
            database.commit()
            AuditService(database).log(
                user_id=draft.approved_by,
                action="outreach.failed",
                entity_type="outreach_draft",
                entity_id=draft.id,
                commit=True,
            )
            N8nWebhookClient().emit("outreach_failed", {"draft_id": str(draft.id)})
            raise
