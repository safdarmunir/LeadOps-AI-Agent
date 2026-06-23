import re
from dataclasses import dataclass


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


@dataclass(frozen=True)
class TextChunk:
    content: str
    index: int


def chunk_text(text: str, *, chunk_size: int, chunk_overlap: int) -> list[TextChunk]:
    if chunk_size <= 0 or chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError(
            "chunk_size must be positive and chunk_overlap must be smaller than chunk_size."
        )
    cleaned = clean_text(text)
    if not cleaned:
        return []
    chunks: list[TextChunk] = []
    start = 0
    index = 0
    while start < len(cleaned):
        end = min(start + chunk_size, len(cleaned))
        if end < len(cleaned):
            boundary = cleaned.rfind(" ", start, end)
            if boundary > start:
                end = boundary
        content = cleaned[start:end].strip()
        if content:
            chunks.append(TextChunk(content=content, index=index))
            index += 1
        if end >= len(cleaned):
            break
        start = max(end - chunk_overlap, start + 1)
    return chunks
