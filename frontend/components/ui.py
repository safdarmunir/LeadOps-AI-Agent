from __future__ import annotations

from typing import Any

import streamlit as st


def apply_theme() -> None:
    st.markdown(
        """
        <style>
        .block-container { max-width: 1350px; padding-top: 2rem; }
        [data-testid="stMetric"] { border: 1px solid #e6e8ee; border-radius: 12px; padding: 0.6rem; }
        .leadops-subtle { color: #5d6675; margin-top: -0.7rem; }
        .status-pill { display: inline-block; background: #e8f1ff; color: #124a91; border-radius: 999px; padding: 0.15rem 0.6rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(title: str, subtitle: str) -> None:
    st.title(title)
    st.markdown(f'<p class="leadops-subtle">{subtitle}</p>', unsafe_allow_html=True)


def show_api_error(error: Exception) -> None:
    st.error(str(error))


def format_lead(lead: dict[str, Any]) -> dict[str, Any]:
    return {
        "Company": lead["company_name"],
        "Contact": lead["contact_name"],
        "Email": lead["email"],
        "Status": lead["status"],
        "Industry": lead.get("industry") or "—",
        "Location": lead.get("location") or "—",
    }
