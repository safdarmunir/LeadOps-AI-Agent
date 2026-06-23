from app.models.user import UserRole

SEARCH_LEADS = "search_leads"
GET_LEAD_DETAILS = "get_lead_details"
QUALIFY_LEAD = "qualify_lead"
CREATE_OUTREACH_DRAFT = "create_outreach_draft"
CREATE_FOLLOW_UP_TASK = "create_follow_up_task"
LIST_PENDING_APPROVALS = "list_pending_approvals"
SEARCH_KNOWLEDGE_BASE = "search_knowledge_base"
SEND_EMAIL = "send_email"

FORBIDDEN_TOOLS = frozenset({SEND_EMAIL})
ROLE_ALLOWED_TOOLS = {
    UserRole.ADMIN: frozenset(
        {
            SEARCH_LEADS,
            GET_LEAD_DETAILS,
            QUALIFY_LEAD,
            CREATE_OUTREACH_DRAFT,
            CREATE_FOLLOW_UP_TASK,
            LIST_PENDING_APPROVALS,
            SEARCH_KNOWLEDGE_BASE,
        }
    ),
    UserRole.SALES_AGENT: frozenset(
        {
            SEARCH_LEADS,
            GET_LEAD_DETAILS,
            QUALIFY_LEAD,
            CREATE_OUTREACH_DRAFT,
            CREATE_FOLLOW_UP_TASK,
            SEARCH_KNOWLEDGE_BASE,
        }
    ),
    UserRole.REVIEWER: frozenset(
        {SEARCH_LEADS, GET_LEAD_DETAILS, LIST_PENDING_APPROVALS, SEARCH_KNOWLEDGE_BASE}
    ),
}


def allowed_tools_for_role(role: UserRole) -> list[str]:
    return sorted(ROLE_ALLOWED_TOOLS[role])


def is_tool_allowed(role: UserRole, tool_name: str) -> bool:
    return tool_name not in FORBIDDEN_TOOLS and tool_name in ROLE_ALLOWED_TOOLS[role]
