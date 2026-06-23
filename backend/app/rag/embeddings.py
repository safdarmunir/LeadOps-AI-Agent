import hashlib
import math
from typing import Protocol

from app.core.config import get_settings


class EmbeddingProvider(Protocol):
    model_name: str

    def embed(self, text: str) -> list[float]: ...


class DeterministicEmbeddingProvider:
    """Stable local hashing embeddings for tests and offline development."""

    def __init__(self, dimensions: int, model_name: str) -> None:
        self.dimensions = dimensions
        self.model_name = model_name

    def embed(self, text: str) -> list[float]:
        values = [0.0] * self.dimensions
        for token in text.lower().split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            values[int.from_bytes(digest[:4], "big") % self.dimensions] += 1.0
        magnitude = math.sqrt(sum(value * value for value in values))
        return [value / magnitude for value in values] if magnitude else values


def get_embedding_provider() -> EmbeddingProvider:
    settings = get_settings()
    if settings.embedding_provider.lower() == "mock":
        return DeterministicEmbeddingProvider(
            settings.embedding_dimensions,
            settings.embedding_model,
        )
    raise ValueError(
        "Only EMBEDDING_PROVIDER=mock is enabled until an external provider is configured."
    )
