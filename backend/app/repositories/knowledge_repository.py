import math
import uuid

from sqlalchemy import Float, cast, func, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument


class KnowledgeRepository:
    def __init__(self, database: Session) -> None:
        self.database = database

    def add_document(self, document: KnowledgeDocument) -> KnowledgeDocument:
        return self._save(document)

    def add_chunks(self, chunks: list[KnowledgeChunk]) -> None:
        self.database.add_all(chunks)
        self.database.commit()

    def list_documents(self) -> list[KnowledgeDocument]:
        return list(
            self.database.scalars(
                select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc())
            )
        )

    def get_document(self, document_id: uuid.UUID) -> KnowledgeDocument | None:
        return self.database.get(KnowledgeDocument, document_id)

    def count_chunks(self, document_id: uuid.UUID) -> int:
        return (
            self.database.scalar(
                select(func.count())
                .select_from(KnowledgeChunk)
                .where(KnowledgeChunk.document_id == document_id)
            )
            or 0
        )

    def list_chunks_for_document(self, document_id: uuid.UUID) -> list[KnowledgeChunk]:
        chunks = list(
            self.database.scalars(
                select(KnowledgeChunk).where(KnowledgeChunk.document_id == document_id)
            )
        )
        return sorted(chunks, key=lambda chunk: int(chunk.metadata_json.get("chunk_index", 0)))

    def delete_document(self, document: KnowledgeDocument) -> None:
        self.database.delete(document)
        self.database.commit()

    def search(
        self,
        embedding: list[float],
        *,
        top_k: int,
        document_id: uuid.UUID | None,
        source_type: str | None,
    ) -> list[tuple[KnowledgeChunk, float]]:
        filters = []
        if document_id:
            filters.append(KnowledgeChunk.document_id == document_id)
        statement = select(KnowledgeChunk, KnowledgeDocument).join(
            KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id
        )
        if source_type:
            statement = statement.where(KnowledgeDocument.source_type == source_type)
        if filters:
            statement = statement.where(*filters)
        if self.database.bind and self.database.bind.dialect.name == "postgresql":
            chunk_count = (
                self.database.scalar(select(func.count()).select_from(KnowledgeChunk)) or 0
            )
            if chunk_count < get_settings().knowledge_exact_search_threshold:
                # IVFFlat with many lists can return no candidates for a small corpus.
                # Force exact sequential distance ordering until the collection is large enough.
                self.database.execute(text("SET LOCAL enable_indexscan = off"))
            distance = cast(KnowledgeChunk.embedding.op("<=>")(embedding), Float)
            ranked_statement = statement.add_columns(distance.label("distance")).order_by(distance)
            rows = self.database.execute(ranked_statement.limit(top_k))
            return [(row[0], 1.0 - float(row[2])) for row in rows]
        rows = self.database.execute(statement).all()
        ranked = [(row[0], _cosine_similarity(embedding, row[0].embedding)) for row in rows]
        return sorted(ranked, key=lambda item: item[1], reverse=True)[:top_k]

    def _save(self, record):
        self.database.add(record)
        self.database.commit()
        self.database.refresh(record)
        return record


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    denominator = math.sqrt(sum(value * value for value in left)) * math.sqrt(
        sum(value * value for value in right)
    )
    if not denominator:
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True)) / denominator
