"""Pure helpers for rendering and safeguarding the Leads page."""

from __future__ import annotations

from typing import Any


def lead_card_lines(lead: dict[str, Any]) -> tuple[str, str, str]:
    """Return clean text lines without Markdown escape sequences."""
    return (
        str(lead["company_name"]),
        str(lead["contact_name"]),
        str(lead["email"]),
    )


def follow_up_card_lines(task: dict[str, Any]) -> tuple[str, str]:
    """Return clean title/description lines for follow-up cards."""
    return str(task["title"]), str(task["description"])


def leads_matching_status(
    leads: list[dict[str, Any]], status: str | None
) -> list[dict[str, Any]]:
    """Defensive UI guard: never render records outside the active status filter."""
    if not status:
        return leads
    return [lead for lead in leads if lead.get("status") == status]
