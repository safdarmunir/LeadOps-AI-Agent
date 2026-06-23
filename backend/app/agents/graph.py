from typing import Any

from app.agents.nodes import (
    classify_intent,
    create_approval_request,
    execute_tool,
    return_response,
    select_tool,
    validate_tool_output,
    validate_user,
)
from app.agents.state import AgentState
from app.agents.tools.controlled_tools import ControlledToolService


def run_agent_graph(initial_state: AgentState, tool_service: ControlledToolService) -> AgentState:
    """Run the controlled graph, with a deterministic fallback when LangGraph is unavailable."""
    try:
        from langgraph.graph import END, StateGraph

        graph = StateGraph(AgentState)
        graph.add_node("validate_user", validate_user)
        graph.add_node("classify_intent", classify_intent)
        graph.add_node("select_tool", select_tool)
        graph.add_node("execute_tool", lambda state: execute_tool(state, tool_service=tool_service))
        graph.add_node("validate_tool_output", validate_tool_output)
        graph.add_node("create_approval_request", create_approval_request)
        graph.add_node("return_response", return_response)
        graph.set_entry_point("validate_user")
        graph.add_edge("validate_user", "classify_intent")
        graph.add_edge("classify_intent", "select_tool")
        graph.add_edge("select_tool", "execute_tool")
        graph.add_edge("execute_tool", "validate_tool_output")
        graph.add_edge("validate_tool_output", "create_approval_request")
        graph.add_edge("create_approval_request", "return_response")
        graph.add_edge("return_response", END)
        return dict(graph.compile().invoke(initial_state))
    except ImportError:
        return _run_fallback(initial_state, tool_service)


def _run_fallback(state: AgentState, tool_service: ControlledToolService) -> AgentState:
    """Equivalent sequential execution for minimal or test environments."""
    current: dict[str, Any] = dict(state)
    for node in (
        validate_user,
        classify_intent,
        select_tool,
        lambda value: execute_tool(value, tool_service=tool_service),
        validate_tool_output,
        create_approval_request,
        return_response,
    ):
        current.update(node(current))
    return current
