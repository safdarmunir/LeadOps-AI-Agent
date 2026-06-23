# n8n Approval Webhook

1. Import `leadops_outreach_approval_workflow.json` into n8n.
2. Set `N8N_WEBHOOK_URL` in the backend to the n8n webhook URL.
3. Set `LEADOPS_BACKEND_URL` in n8n for the health/status request.
4. Leave the Gmail node disabled for local development; it creates a draft if explicitly enabled and never replaces LeadOps approval controls.

The backend emits `outreach_approved`, `outreach_sent`, `outreach_failed`, `lead_qualified`, and `followup_created` payloads. The fake email provider remains the default transport.
