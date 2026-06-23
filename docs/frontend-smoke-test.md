# Frontend smoke test

Run the stack with `docker compose up --build`, apply migrations, and create an administrator using the trusted bootstrap command. Open `http://localhost:8501` and complete this short flow:

1. Sign in as the administrator; verify the sidebar contains Leads, AI Assistant, Knowledge Base, Outreach Approvals, Follow-Ups, and Audit Logs.
2. Create a synthetic lead, open it, run qualification, and create an outreach draft. Confirm the draft reads `pending_approval` and no delivery occurs.
3. Open Outreach Approvals, approve the draft, then return to the lead and queue it. The fake provider records only a simulated delivery.
4. Upload a small TXT file as an administrator, search it, and confirm each displayed answer citation names a returned source chunk.
5. Create and complete a follow-up, then confirm the Audit Logs page records the controlled workflow actions.
6. Sign in as a sales agent and verify only assigned leads/follow-ups are visible. Sign in as a reviewer and verify lead editing and follow-up completion controls are absent while approval controls remain available.

Do not use real contacts, patient data, or production credentials in this flow.
