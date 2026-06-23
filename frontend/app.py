from __future__ import annotations

import os
from datetime import UTC, datetime
from uuid import uuid4

import streamlit as st

from components.knowledge import can_start_upload, upload_limit_label
from components.leads import (
    follow_up_card_lines,
    lead_card_lines,
    leads_matching_status,
)
from components.ui import apply_theme, format_lead, page_header, show_api_error
from services.api import ApiClient, ApiError

BACKEND_URL = os.getenv("BACKEND_BASE_URL", "http://localhost:8000")
EDITOR_ROLES = {"admin", "sales_agent"}
APPROVER_ROLES = {"admin", "reviewer"}


def client() -> ApiClient:
    return ApiClient(BACKEND_URL, st.session_state.get("access_token"))


def initialize_session() -> None:
    st.session_state.setdefault("access_token", None)
    st.session_state.setdefault("user", None)
    st.session_state.setdefault("page", "Leads")
    st.session_state.setdefault("selected_lead_id", None)
    st.session_state.setdefault("chat_history", [])


def logout() -> None:
    for key in ("access_token", "user", "selected_lead_id", "chat_history"):
        st.session_state.pop(key, None)
    st.session_state.page = "Leads"
    st.rerun()


def login_page() -> None:
    left, center, right = st.columns([1, 1.25, 1])
    with center:
        st.title("LeadOps AI Agent")
        st.caption(
            "Controlled lead operations. Drafts require human approval; delivery is simulated."
        )
        with st.form("login", clear_on_submit=False):
            email = st.text_input("Email", autocomplete="email")
            password = st.text_input(
                "Password", type="password", autocomplete="current-password"
            )
            submitted = st.form_submit_button(
                "Sign in", type="primary", use_container_width=True
            )
        if submitted:
            try:
                token = client().login(email, password)["access_token"]
                authenticated_client = ApiClient(BACKEND_URL, token)
                st.session_state.access_token = token
                st.session_state.user = authenticated_client.me()
                st.rerun()
            except ApiError as error:
                show_api_error(error)
        st.info(
            "Use an account created through the trusted backend bootstrap or registration flow."
        )


def sidebar() -> None:
    user = st.session_state.user
    role = user["role"]
    st.sidebar.title("LeadOps")
    st.sidebar.caption(f"{user['full_name']} | {role.replace('_', ' ').title()}")
    pages = ["Leads", "AI Assistant", "Knowledge Base", "Follow-Ups"]
    if role in APPROVER_ROLES:
        pages.append("Outreach Approvals")
    if role == "admin":
        pages.append("Audit Logs")
    if st.session_state.selected_lead_id:
        pages.insert(1, "Lead Detail")
    current = st.session_state.page if st.session_state.page in pages else "Leads"
    st.session_state.page = st.sidebar.radio(
        "Workspace", pages, index=pages.index(current)
    )
    st.sidebar.divider()
    st.sidebar.caption(
        "JWT is retained only in this browser session and never placed in URLs or logs."
    )
    st.sidebar.button("Sign out", on_click=logout, use_container_width=True)


def lead_values(prefix: str, existing: dict | None = None) -> dict:
    existing = existing or {}
    statuses = [
        "new",
        "contacted",
        "qualified",
        "meeting_booked",
        "follow_up",
        "lost",
        "do_not_contact",
    ]
    default_status = existing.get("status", "new")
    return {
        "company_name": st.text_input(
            "Company name",
            value=existing.get("company_name", ""),
            key=f"{prefix}-company",
        ),
        "contact_name": st.text_input(
            "Contact name",
            value=existing.get("contact_name", ""),
            key=f"{prefix}-contact",
        ),
        "email": st.text_input(
            "Email", value=existing.get("email", ""), key=f"{prefix}-email"
        ),
        "phone": st.text_input(
            "Phone", value=existing.get("phone") or "", key=f"{prefix}-phone"
        )
        or None,
        "website": st.text_input(
            "Website", value=existing.get("website") or "", key=f"{prefix}-website"
        )
        or None,
        "industry": st.text_input(
            "Industry", value=existing.get("industry") or "", key=f"{prefix}-industry"
        )
        or None,
        "location": st.text_input(
            "Location", value=existing.get("location") or "", key=f"{prefix}-location"
        )
        or None,
        "employee_count": st.number_input(
            "Employee count",
            min_value=1,
            value=existing.get("employee_count") or 1,
            key=f"{prefix}-employees",
        ),
        "annual_revenue_range": st.text_input(
            "Annual revenue range",
            value=existing.get("annual_revenue_range") or "",
            key=f"{prefix}-revenue",
        )
        or None,
        "lead_source": st.text_input(
            "Lead source",
            value=existing.get("lead_source") or "",
            key=f"{prefix}-source",
        )
        or None,
        "status": st.selectbox(
            "Status",
            statuses,
            index=statuses.index(default_status),
            key=f"{prefix}-status",
        ),
        "notes": st.text_area(
            "Notes", value=existing.get("notes") or "", key=f"{prefix}-notes"
        )
        or None,
        "is_do_not_contact": st.checkbox(
            "Do not contact",
            value=existing.get("is_do_not_contact", False),
            key=f"{prefix}-dnc",
        ),
    }


def leads_page() -> None:
    page_header(
        "Leads", "Search, filter, and manage synthetic B2B medical-billing leads."
    )
    role = st.session_state.user["role"]
    with st.expander("Search and filters", expanded=True):
        one, two, three, four = st.columns(4)
        search = one.text_input(
            "Search",
            placeholder="Company, contact, or email",
            key="lead-filter-search",
        )
        status = two.selectbox(
            "Status",
            [
                "",
                "new",
                "contacted",
                "qualified",
                "meeting_booked",
                "follow_up",
                "lost",
                "do_not_contact",
            ],
            key="lead-filter-status",
        )
        industry = three.text_input("Industry", key="lead-filter-industry")
        location = four.text_input("Location", key="lead-filter-location")
    try:
        result = client().leads(
            search=search,
            status=status or None,
            industry=industry,
            location=location,
            limit=100,
            offset=0,
        )
    except ApiError as error:
        show_api_error(error)
        return
    visible_leads = leads_matching_status(result["items"], status or None)
    st.caption(f"{len(visible_leads)} lead(s) found")
    for lead in visible_leads:
        columns = st.columns([4, 2, 1])
        company_name, contact_name, email = lead_card_lines(lead)
        columns[0].markdown(f"**{company_name}**")
        columns[0].caption(contact_name)
        columns[0].caption(email)
        columns[1].write(f"{lead['status']}\n\n{lead.get('location') or '—'}")
        if columns[2].button("Open", key=f"open-{lead['id']}"):
            st.session_state.selected_lead_id = lead["id"]
            st.session_state.page = "Lead Detail"
            st.rerun()
    if role in EDITOR_ROLES:
        with st.expander("Create lead"):
            with st.form("create-lead"):
                values = lead_values("create")
                created = st.form_submit_button("Create lead", type="primary")
            if created:
                try:
                    new_lead = client().create_lead(values)
                    st.success("Lead created.")
                    st.session_state.selected_lead_id = new_lead["id"]
                    st.session_state.page = "Lead Detail"
                    st.rerun()
                except ApiError as error:
                    show_api_error(error)


def lead_detail_page() -> None:
    lead_id = st.session_state.selected_lead_id
    if not lead_id:
        st.session_state.page = "Leads"
        st.rerun()
    try:
        lead = client().lead(lead_id)
        activity = client().lead_activity(lead_id)
        follow_ups = [
            item for item in client().follow_ups() if item["lead_id"] == lead_id
        ]
    except ApiError as error:
        show_api_error(error)
        return
    role = st.session_state.user["role"]
    top, back = st.columns([6, 1])
    top.title(lead["company_name"])
    if back.button("Back"):
        st.session_state.selected_lead_id = None
        st.session_state.page = "Leads"
        st.rerun()
    st.caption(f"{lead['contact_name']} | {lead['email']} | {lead['status']}")
    information, history, actions = st.tabs(
        ["Lead information", "Activity history", "Actions"]
    )
    with information:
        st.json(format_lead(lead), expanded=False)
        if role in EDITOR_ROLES:
            with st.expander("Edit lead"):
                with st.form("edit-lead"):
                    values = lead_values("edit", lead)
                    saved = st.form_submit_button("Save changes", type="primary")
                if saved:
                    try:
                        client().update_lead(lead_id, values)
                        st.success("Lead updated.")
                        st.rerun()
                    except ApiError as error:
                        show_api_error(error)
    with history:
        qualification_tab, draft_tab, followup_tab, call_tab = st.tabs(
            [
                "Qualification history",
                "Outreach drafts",
                "Follow-up tasks",
                "Call summaries",
            ]
        )
        with qualification_tab:
            if activity["qualifications"]:
                st.dataframe(
                    activity["qualifications"],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("No qualification results yet.")
        with draft_tab:
            if activity["drafts"]:
                for draft in activity["drafts"]:
                    with st.expander(f"{draft['status']} — {draft['subject']}"):
                        st.write(draft["body"])
                        st.caption(f"Created {draft['created_at']}")
                        if role in EDITOR_ROLES and draft["status"] == "approved":
                            if st.button(
                                "Queue simulated delivery", key=f"queue-{draft['id']}"
                            ):
                                try:
                                    client().queue_draft(draft["id"], f"ui-{uuid4()}")
                                    st.success("Draft queued for simulated delivery.")
                                    st.rerun()
                                except ApiError as error:
                                    show_api_error(error)
            else:
                st.info("No outreach drafts yet.")
        with followup_tab:
            st.dataframe(
                follow_ups, use_container_width=True, hide_index=True
            ) if follow_ups else st.info("No follow-ups yet.")
        with call_tab:
            st.dataframe(
                activity["calls"], use_container_width=True, hide_index=True
            ) if activity["calls"] else st.info("No call summaries yet.")
    with actions:
        if role not in EDITOR_ROLES:
            st.info("Your reviewer role is read-only outside the approval queue.")
            return
        first, second, third = st.tabs(
            ["Qualify", "Draft outreach", "Create follow-up / call summary"]
        )
        with first:
            if st.button("Run controlled qualification", type="primary"):
                try:
                    result = client().qualify(lead_id)
                    st.success(
                        f"Qualification complete: {result['category']} ({result['score']}/100)"
                    )
                    st.json(result)
                except ApiError as error:
                    show_api_error(error)
        with second:
            with st.form("new-draft"):
                subject = st.text_input("Subject")
                body = st.text_area("Draft body", height=180)
                draft_created = st.form_submit_button("Create pending-approval draft")
            if draft_created:
                try:
                    client().create_draft(lead_id, subject, body)
                    st.success(
                        "Draft created with pending_approval status. Nothing was sent."
                    )
                    st.rerun()
                except ApiError as error:
                    show_api_error(error)
        with third:
            with st.form("new-follow-up"):
                title = st.text_input("Follow-up title")
                description = st.text_area("Description")
                due_date = st.date_input("Due date")
                followup_created = st.form_submit_button("Create follow-up")
            if followup_created:
                try:
                    client().create_follow_up(
                        lead_id,
                        {
                            "title": title,
                            "description": description,
                            "due_at": due_date.isoformat(),
                        },
                    )
                    st.success("Follow-up created.")
                except ApiError as error:
                    show_api_error(error)
            with st.form("new-call-summary"):
                summary = st.text_area("Call summary")
                sentiment = st.selectbox(
                    "Sentiment", ["neutral", "positive", "negative"]
                )
                next_step = st.text_input("Next step")
                call_created = st.form_submit_button("Save call summary")
            if call_created:
                try:
                    client().create_call_summary(
                        lead_id,
                        {
                            "call_date": datetime.now(UTC).isoformat(),
                            "summary": summary,
                            "sentiment": sentiment,
                            "next_step": next_step or None,
                        },
                    )
                    st.success("Call summary saved.")
                except ApiError as error:
                    show_api_error(error)


def assistant_page() -> None:
    page_header(
        "AI Assistant",
        "Controlled tools only. The assistant cannot send outreach or make external changes.",
    )
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.write(message["content"])
    query = st.chat_input(
        "Ask about leads, qualification, drafts, follow-ups, or knowledge"
    )
    if not query:
        return
    st.session_state.chat_history.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.write(query)
    with st.chat_message("assistant"):
        with st.spinner("Running controlled tools..."):
            try:
                response = client().agent_chat(query, st.session_state.selected_lead_id)
                st.write(response["final_response"])
                if response["pending_approval_required"]:
                    st.warning(
                        "Approval required: the result is a draft only; no outreach was sent."
                    )
                with st.expander("Structured result and tool activity"):
                    st.json(response)
                st.session_state.chat_history.append(
                    {"role": "assistant", "content": response["final_response"]}
                )
            except ApiError as error:
                show_api_error(error)


def knowledge_page() -> None:
    page_header(
        "Knowledge Base",
        "Search grounded documents. Citations are provided by retrieved chunks only.",
    )
    role = st.session_state.user["role"]
    if role == "admin":
        uploaded = st.file_uploader(
            "Upload PDF, TXT, or Markdown",
            type=["pdf", "txt", "md"],
            help=upload_limit_label(),
        )
        st.caption(upload_limit_label())
        if uploaded:
            st.caption(f"Selected: {uploaded.name}")
        else:
            st.info("Select a PDF, TXT, or Markdown file to enable uploading.")
        upload_requested = st.button(
            "Upload and process",
            type="primary",
            disabled=not can_start_upload(uploaded),
            key="knowledge-upload-button",
        )
        if upload_requested and uploaded:
            progress = st.progress(15, text="Uploading and extracting text...")
            try:
                progress.progress(60, text="Creating chunks and embeddings...")
                document = client().upload_document(uploaded)
                progress.progress(100, text="Document processed.")
                st.success(f"{document['filename']} is {document['status']}.")
            except ApiError as error:
                progress.empty()
                show_api_error(error)
    with st.form("knowledge-search"):
        query = st.text_input("Search the knowledge base")
        source_type = st.selectbox("Source type", ["", "pdf", "txt", "md"])
        top_k = st.slider("Results", 1, 10, 5)
        searched = st.form_submit_button("Search")
    if searched:
        try:
            response = client().search_knowledge(query, top_k, source_type or None)
            st.write(response["answer"])
            st.caption(
                "Citations: "
                + (
                    ", ".join(response["citations"])
                    or "No grounded citation available."
                )
            )
            for chunk in response["chunks"]:
                with st.expander(
                    f"{chunk['filename']}#{chunk['chunk_index']} ({chunk['score']:.3f})"
                ):
                    st.write(chunk["content"])
        except ApiError as error:
            show_api_error(error)
    try:
        documents = client().documents()
        st.subheader("Documents")
        st.dataframe(documents, use_container_width=True, hide_index=True)
    except ApiError as error:
        show_api_error(error)


def approvals_page() -> None:
    page_header(
        "Outreach Approvals",
        "Approve or reject drafts. Approved drafts are still simulated and require queueing.",
    )
    try:
        drafts = client().pending_drafts()
    except ApiError as error:
        show_api_error(error)
        return
    if not drafts:
        st.info("No drafts are awaiting approval.")
        return
    for draft in drafts:
        with st.expander(f"{draft['subject']} | lead {draft['lead_id']}"):
            st.write(draft["body"])
            notes = st.text_area("Approval notes", key=f"notes-{draft['id']}")
            approve, reject = st.columns(2)
            if approve.button("Approve", key=f"approve-{draft['id']}", type="primary"):
                try:
                    client().decide_draft(draft["id"], "approve", notes)
                    st.success("Draft approved. It has not been sent.")
                    st.rerun()
                except ApiError as error:
                    show_api_error(error)
            if reject.button("Reject", key=f"reject-{draft['id']}"):
                try:
                    client().decide_draft(draft["id"], "reject", notes)
                    st.success("Draft rejected.")
                    st.rerun()
                except ApiError as error:
                    show_api_error(error)


def follow_ups_page() -> None:
    page_header(
        "Follow-Ups", "Track next steps for the leads you are permitted to access."
    )
    try:
        tasks = client().follow_ups()
    except ApiError as error:
        show_api_error(error)
        return
    statuses = sorted({task["status"] for task in tasks})
    selected = st.selectbox("Status", ["all", *statuses])
    due_before = st.date_input("Due on or before", value=None)
    filtered = [
        task for task in tasks if selected == "all" or task["status"] == selected
    ]
    if due_before:
        filtered = [
            task
            for task in filtered
            if task.get("due_at") and task["due_at"][:10] <= due_before.isoformat()
        ]
    if not filtered:
        st.info("No matching follow-ups.")
        return
    for task in filtered:
        columns = st.columns([5, 2, 1])
        title, description = follow_up_card_lines(task)
        columns[0].markdown(f"**{title}**")
        columns[0].caption(description)
        columns[1].write(f"{task['status']}\n\n{task.get('due_at') or 'No due date'}")
        if (
            st.session_state.user["role"] in EDITOR_ROLES
            and task["status"] != "completed"
        ):
            if columns[2].button("Complete", key=f"complete-{task['id']}"):
                try:
                    client().update_follow_up(task["id"], "completed")
                    st.success("Follow-up completed.")
                    st.rerun()
                except ApiError as error:
                    show_api_error(error)


def audit_logs_page() -> None:
    page_header(
        "Audit Logs",
        "Administrator-only record of security and controlled-workflow events.",
    )
    try:
        logs = client().audit_logs()
        st.dataframe(logs, use_container_width=True, hide_index=True)
    except ApiError as error:
        show_api_error(error)


def main() -> None:
    st.set_page_config(page_title="LeadOps AI Agent", page_icon="LO", layout="wide")
    apply_theme()
    initialize_session()
    if not st.session_state.access_token or not st.session_state.user:
        login_page()
        return
    sidebar()
    pages = {
        "Leads": leads_page,
        "Lead Detail": lead_detail_page,
        "AI Assistant": assistant_page,
        "Knowledge Base": knowledge_page,
        "Outreach Approvals": approvals_page,
        "Follow-Ups": follow_ups_page,
        "Audit Logs": audit_logs_page,
    }
    pages[st.session_state.page]()


if __name__ == "__main__":
    main()
