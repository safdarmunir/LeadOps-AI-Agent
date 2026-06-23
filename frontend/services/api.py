"""Small, timeout-bounded client for the LeadOps backend API."""

from __future__ import annotations

from typing import Any

import requests


class ApiError(Exception):
    """Safe message suitable for display in the Streamlit UI."""


class ApiClient:
    def __init__(self, base_url: str, access_token: str | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.access_token = access_token

    def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
    ) -> Any:
        headers = (
            {"Authorization": f"Bearer {self.access_token}"}
            if self.access_token
            else {}
        )
        try:
            response = requests.request(
                method,
                f"{self.base_url}{path}",
                headers=headers,
                json=json,
                params={
                    key: value
                    for key, value in (params or {}).items()
                    if value not in (None, "")
                },
                files=files,
                timeout=(3, 15),
            )
        except requests.RequestException as error:
            raise ApiError(
                "The LeadOps service is unavailable. Please try again shortly."
            ) from error
        if response.status_code == 204:
            return None
        if 200 <= response.status_code < 300:
            return response.json()
        if response.status_code >= 500:
            raise ApiError(
                "The LeadOps service could not process that request. Please try again."
            )
        try:
            detail = response.json().get("detail", "Request was not accepted.")
        except ValueError:
            detail = "Request was not accepted."
        raise ApiError(str(detail))

    def login(self, email: str, password: str) -> dict[str, str]:
        return self._request(
            "POST", "/auth/login", json={"email": email, "password": password}
        )

    def me(self) -> dict[str, Any]:
        return self._request("GET", "/auth/me")

    def leads(self, **params: Any) -> dict[str, Any]:
        return self._request("GET", "/leads", params=params)

    def lead(self, lead_id: str) -> dict[str, Any]:
        return self._request("GET", f"/leads/{lead_id}")

    def create_lead(self, values: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", "/leads", json=values)

    def update_lead(self, lead_id: str, values: dict[str, Any]) -> dict[str, Any]:
        return self._request("PATCH", f"/leads/{lead_id}", json=values)

    def qualify(self, lead_id: str) -> dict[str, Any]:
        return self._request("POST", f"/leads/{lead_id}/qualify")

    def lead_activity(self, lead_id: str) -> dict[str, list[dict[str, Any]]]:
        return {
            "qualifications": self._request("GET", f"/leads/{lead_id}/qualifications"),
            "drafts": self._request("GET", f"/leads/{lead_id}/outreach"),
            "calls": self._request("GET", f"/leads/{lead_id}/call-summaries"),
        }

    def create_draft(self, lead_id: str, subject: str, body: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/leads/{lead_id}/outreach/draft",
            json={"subject": subject, "body": body},
        )

    def create_follow_up(self, lead_id: str, values: dict[str, Any]) -> dict[str, Any]:
        return self._request("POST", f"/leads/{lead_id}/followups", json=values)

    def create_call_summary(
        self, lead_id: str, values: dict[str, Any]
    ) -> dict[str, Any]:
        return self._request("POST", f"/leads/{lead_id}/call-summary", json=values)

    def agent_chat(self, query: str, lead_id: str | None = None) -> dict[str, Any]:
        return self._request(
            "POST", "/agent/chat", json={"user_query": query, "lead_id": lead_id}
        )

    def documents(self) -> list[dict[str, Any]]:
        return self._request("GET", "/knowledge/documents")

    def upload_document(self, uploaded_file: Any) -> dict[str, Any]:
        return self._request(
            "POST",
            "/knowledge/upload",
            files={
                "file": (
                    uploaded_file.name,
                    uploaded_file.getvalue(),
                    uploaded_file.type,
                )
            },
        )

    def search_knowledge(
        self, query: str, top_k: int, source_type: str | None
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/knowledge/search",
            json={"query": query, "top_k": top_k, "source_type": source_type},
        )

    def delete_document(self, document_id: str) -> None:
        return self._request("DELETE", f"/knowledge/documents/{document_id}")

    def pending_drafts(self) -> list[dict[str, Any]]:
        return self._request("GET", "/outreach/pending")

    def decide_draft(self, draft_id: str, action: str, notes: str) -> dict[str, Any]:
        return self._request(
            "POST", f"/outreach/{draft_id}/{action}", json={"notes": notes or None}
        )

    def queue_draft(self, draft_id: str, idempotency_key: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/outreach/{draft_id}/queue",
            json={"idempotency_key": idempotency_key},
        )

    def follow_ups(self) -> list[dict[str, Any]]:
        return self._request("GET", "/followups")

    def update_follow_up(self, task_id: str, status: str) -> dict[str, Any]:
        return self._request("PATCH", f"/followups/{task_id}", json={"status": status})

    def audit_logs(self) -> list[dict[str, Any]]:
        return self._request("GET", "/audit-logs", params={"limit": 200})
