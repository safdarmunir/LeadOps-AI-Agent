from frontend.components.knowledge import can_start_upload, upload_limit_label


def test_upload_button_state_requires_a_selected_file() -> None:
    assert not can_start_upload(None)
    assert can_start_upload(object())


def test_upload_limit_matches_backend_default() -> None:
    assert upload_limit_label() == "Maximum upload size: 10 MB."
