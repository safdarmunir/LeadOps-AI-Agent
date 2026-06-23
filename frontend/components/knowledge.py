"""Pure display helpers for the Knowledge Base upload workflow."""

MAX_UPLOAD_BYTES = 10_000_000


def can_start_upload(uploaded_file: object | None) -> bool:
    return uploaded_file is not None


def upload_limit_label() -> str:
    return f"Maximum upload size: {MAX_UPLOAD_BYTES // 1_000_000} MB."
