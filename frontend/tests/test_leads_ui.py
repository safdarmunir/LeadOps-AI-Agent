from frontend.components.leads import (
    follow_up_card_lines,
    lead_card_lines,
    leads_matching_status,
)


def test_lead_card_lines_are_clean_and_separate() -> None:
    lead = {
        "company_name": "Meridian Medical Collections",
        "contact_name": "Omar Ali",
        "email": "omar.ali@meridian-collections.example",
    }

    assert lead_card_lines(lead) == (
        "Meridian Medical Collections",
        "Omar Ali",
        "omar.ali@meridian-collections.example",
    )


def test_status_filter_only_returns_visible_matching_records() -> None:
    leads = [
        {"id": "lost", "status": "lost"},
        {"id": "new", "status": "new"},
    ]

    visible = leads_matching_status(leads, "lost")

    assert [lead["id"] for lead in visible] == ["lost"]
    assert len(visible) == 1


def test_follow_up_card_lines_do_not_include_escape_sequences() -> None:
    task = {
        "title": "Synthetic follow-up for Apex Revenue Partners",
        "description": "Review qualification context and use only approval-gated drafting.",
    }

    assert follow_up_card_lines(task) == (task["title"], task["description"])
