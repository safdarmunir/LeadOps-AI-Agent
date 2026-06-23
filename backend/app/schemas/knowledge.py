import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    source_type: str
    status: str
    uploaded_by: uuid.UUID | None
    created_at: datetime
    processed_at: datetime | None


class KnowledgeDocumentDetail(KnowledgeDocumentRead):
    chunk_count: int


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=20)
    document_id: uuid.UUID | None = None
    source_type: str | None = Field(default=None, pattern="^(pdf|txt|md)$")


class KnowledgeSearchChunk(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    source_type: str
    chunk_index: int
    content: str
    score: float


class KnowledgeSearchResponse(BaseModel):
    answer: str
    citations: list[str]
    chunks: list[KnowledgeSearchChunk]
