from pathlib import Path

from pypdf import PdfReader

SUPPORTED_SOURCE_TYPES = {"pdf", "txt", "md"}


def source_type_for_filename(filename: str) -> str:
    suffix = Path(filename).suffix.lower().lstrip(".")
    if suffix == "markdown":
        suffix = "md"
    if suffix not in SUPPORTED_SOURCE_TYPES:
        raise ValueError("Only PDF, TXT, and Markdown files are supported.")
    return suffix


def extract_text(content: bytes, source_type: str) -> str:
    if source_type in {"txt", "md"}:
        return content.decode("utf-8", errors="replace")
    if source_type == "pdf":
        from io import BytesIO

        reader = PdfReader(BytesIO(content), strict=False)
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    raise ValueError("Unsupported document source type.")
