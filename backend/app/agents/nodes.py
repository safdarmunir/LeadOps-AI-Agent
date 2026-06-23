from typing import Any

from app.agents.policies import (
    CREATE_FOLLOW_UP_TASK,
    CREATE_OUTREACH_DRAFT,
    GET_LEAD_DETAILS,
    LIST_PENDING_APPROVALS,
    QUALIFY_LEAD,
    SEARCH_KNOWLEDGE_BASE,
    SEARCH_LEADS,
    allowed_tools_for_role,
)
from app.agents.state import AgentState
from app.agents.tools.controlled_tools import ControlledToolService
from app.models.user import UserRole


def validate_user(state: AgentState) -> AgentState:
    role = UserRole(state["role"])
    return {
        "allowed_tools": allowed_tools_for_role(role),
        "tool_results": [],
        "fallback_used": False,
    }


def classify_intent(state: AgentState) -> AgentState:
    query = state["user_query"].lower()
    if "send" in query or "deliver" in query:
        selected_tool = "send_email"
    elif any(
        phrase in query
        for phrase in ("knowledge", "document", "policy", "service", "services", "what does")
    ):
        selected_tool = SEARCH_KNOWLEDGE_BASE
    elif "pending approval" in query or "pending draft" in query:
        selected_tool = LIST_PENDING_APPROVALS
    elif "follow up" in query or "follow-up" in query:
        selected_tool = CREATE_FOLLOW_UP_TASK
    elif "draft" in query or "outreach" in query:
        selected_tool = CREATE_OUTREACH_DRAFT
    elif "qualif" in query or "score" in query:
        selected_tool = QUALIFY_LEAD
    elif state.get("lead_id"):
        selected_tool = GET_LEAD_DETAILS
    elif any(term in query for term in ("lead", "company", "contact", "email", "owner")):
        selected_tool = SEARCH_LEADS
    else:
        # General questions are best answered from uploaded, citation-backed knowledge.
        selected_tool = SEARCH_KNOWLEDGE_BASE
    return {"selected_tool": selected_tool}


def select_tool(state: AgentState) -> AgentState:
    """Select only; ControlledToolService enforces and logs the policy decision."""
    return {}


def execute_tool(state: AgentState, *, tool_service: ControlledToolService) -> AgentState:
    tool_input: dict[str, Any] = {"lead_id": state.get("lead_id")}
    if state["selected_tool"] == SEARCH_LEADS:
        tool_input = {"search": state["user_query"]}
    if state["selected_tool"] == SEARCH_KNOWLEDGE_BASE:
        tool_input = {"query": state["user_query"]}
    result = tool_service.execute(state["selected_tool"], tool_input)
    return {"tool_results": [result], "fallback_used": bool(result.get("fallback_used", False))}


def validate_tool_output(state: AgentState) -> AgentState:
    if not state.get("tool_results"):
        raise ValueError("Tool did not return a result.")
    return {}


def create_approval_request(state: AgentState) -> AgentState:
    is_outreach = state.get("selected_tool") == CREATE_OUTREACH_DRAFT
    return {"pending_approval_required": is_outreach}


def return_response(state: AgentState) -> AgentState:
    selected_tool = state["selected_tool"]
    if selected_tool == CREATE_OUTREACH_DRAFT:
        response = "Created an outreach draft in pending approval. No email was sent."
    elif selected_tool == QUALIFY_LEAD:
        response = "Created a structured lead qualification result."
    elif selected_tool == CREATE_FOLLOW_UP_TASK:
        response = "Created an internal follow-up task."
    elif selected_tool == LIST_PENDING_APPROVALS:
        response = "Retrieved pending approval drafts."
    elif selected_tool == SEARCH_KNOWLEDGE_BASE:
        result = state["tool_results"][0]
        response = str(result.get("answer", "No relevant knowledge-base content was found."))
    else:
        response = "Retrieved the requested lead information."
    return {"final_response": response}
