from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    user_id: str
    role: str
    user_query: str
    lead_id: str | None
    messages: list[dict[str, str]]
    allowed_tools: list[str]
    tool_results: list[dict[str, Any]]
    pending_approval_required: bool
    final_response: str
    selected_tool: str
    fallback_used: bool
    request_ip: str | None
