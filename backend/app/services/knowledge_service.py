import re
import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.storage_provider import LocalStorageProvider, StorageProvider
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.rag.chunking import chunk_text
from app.rag.embeddings import EmbeddingProvider, get_embedding_provider
from app.rag.ingestion import extract_text, source_type_for_filename
from app.repositories.knowledge_repository import KnowledgeRepository
from app.schemas.knowledge import (
    KnowledgeDocumentDetail,
    KnowledgeDocumentRead,
    KnowledgeSearchChunk,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)


class KnowledgeService:
    def __init__(
        self,
        database: Session,
        *,
        storage: StorageProvider | None = None,
        embeddings: EmbeddingProvider | None = None,
    ) -> None:
        settings = get_settings()
        self.repository = KnowledgeRepository(database)
        self.storage = storage or LocalStorageProvider(settings.knowledge_storage_dir)
        self.embeddings = embeddings or get_embedding_provider()
        self.chunk_size = settings.knowledge_chunk_size
        self.chunk_overlap = settings.knowledge_chunk_overlap
        self.max_upload_bytes = settings.knowledge_max_upload_bytes

    def upload(self, *, filename: str, content: bytes, user_id: uuid.UUID) -> KnowledgeDocumentRead:
        if not content:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="File is empty.",
            )
        if len(content) > self.max_upload_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="File is too large.",
            )
        try:
            source_type = source_type_for_filename(filename)
            text = extract_text(content, source_type)
        except (UnicodeError, ValueError) as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(error),
            ) from None
        chunks = chunk_text(text, chunk_size=self.chunk_size, chunk_overlap=self.chunk_overlap)
        if not chunks:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No indexable text could be extracted.",
            )
        storage_path = self.storage.save(filename, content)
        document = self.repository.add_document(
            KnowledgeDocument(
                filename=filename,
                source_type=source_type,
                storage_path=storage_path,
                status="processing",
                uploaded_by=user_id,
            )
        )
        try:
            records = [
                KnowledgeChunk(
                    document_id=document.id,
                    content=chunk.content,
                    metadata_json={
                        "chunk_index": chunk.index,
                        "filename": filename,
                        "source_type": source_type,
                    },
                    embedding=self.embeddings.embed(chunk.content),
                )
                for chunk in chunks
            ]
            self.repository.add_chunks(records)
            document.status = "processed"
            document.processed_at = datetime.now(UTC)
            self.repository.add_document(document)
        except Exception:
            self.storage.delete(storage_path)
            self.repository.delete_document(document)
            raise
        return KnowledgeDocumentRead.model_validate(document)

    def list_documents(self) -> list[KnowledgeDocumentRead]:
        return [
            KnowledgeDocumentRead.model_validate(document)
            for document in self.repository.list_documents()
        ]

    def get_document(self, document_id: uuid.UUID) -> KnowledgeDocumentDetail:
        document = self.repository.get_document(document_id)
        if document is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge document not found.",
            )
        return KnowledgeDocumentDetail(
            **KnowledgeDocumentRead.model_validate(document).model_dump(),
            chunk_count=self.repository.count_chunks(document.id),
        )

    def delete_document(self, document_id: uuid.UUID) -> None:
        document = self.repository.get_document(document_id)
        if document is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge document not found.",
            )
        self.storage.delete(document.storage_path)
        self.repository.delete_document(document)

    def search(self, payload: KnowledgeSearchRequest) -> KnowledgeSearchResponse:
        query_embedding = self.embeddings.embed(payload.query)
        matches = self.repository.search(
            query_embedding,
            top_k=payload.top_k,
            document_id=payload.document_id,
            source_type=payload.source_type,
        )
        chunks: list[KnowledgeSearchChunk] = []
        for chunk, score in matches:
            document = self.repository.get_document(chunk.document_id)
            if document is None:
                continue
            chunks.append(
                KnowledgeSearchChunk(
                    chunk_id=chunk.id,
                    document_id=document.id,
                    filename=document.filename,
                    source_type=document.source_type,
                    chunk_index=int(chunk.metadata_json["chunk_index"]),
                    content=chunk.content,
                    score=round(score, 6),
                )
            )
        citations = [f"{chunk.filename}#chunk-{chunk.chunk_index}" for chunk in chunks]
        answer_chunks = self._service_context_chunks(payload.query, chunks)
        service_summary = self._service_summary(payload.query, answer_chunks)
        if service_summary is not None:
            answer, citations = service_summary
        else:
            answer = self._grounded_answer(chunks, citations)
        return KnowledgeSearchResponse(answer=answer, citations=citations, chunks=chunks)

    def _service_context_chunks(
        self,
        query: str,
        chunks: list[KnowledgeSearchChunk],
    ) -> list[KnowledgeSearchChunk]:
        if not self._is_service_query(query) or not chunks:
            return chunks
        scores_by_document: dict[uuid.UUID, float] = {}
        for chunk in chunks:
            scores_by_document[chunk.document_id] = (
                scores_by_document.get(chunk.document_id, 0.0) + chunk.score
            )
        document_id = max(scores_by_document, key=scores_by_document.get)
        source_chunk = next(chunk for chunk in chunks if chunk.document_id == document_id)
        return [
            KnowledgeSearchChunk(
                chunk_id=chunk.id,
                document_id=document_id,
                filename=source_chunk.filename,
                source_type=source_chunk.source_type,
                chunk_index=int(chunk.metadata_json.get("chunk_index", 0)),
                content=chunk.content,
                score=0.0,
            )
            for chunk in self.repository.list_chunks_for_document(document_id)
        ]

    @staticmethod
    def _is_service_query(query: str) -> bool:
        query_lower = query.lower()
        return any(keyword in query_lower for keyword in ("service", "provide", "offer"))

    @classmethod
    def _service_summary(
        cls,
        query: str,
        chunks: list[KnowledgeSearchChunk],
    ) -> tuple[str, list[str]] | None:
        if not cls._is_service_query(query):
            return None
        service_names = (
            "Medical Billing",
            "Provider Credentialing",
            "Medical Coding",
            "Denial Management",
            "Front Desk Support",
            "Additional Services",
        )
        names_pattern = "|".join(re.escape(name) for name in service_names)
        section_pattern = re.compile(
            rf"###\s+(?P<name>{names_pattern})\s*(?P<body>.*?)"
            rf"(?=\s+###\s+(?:{names_pattern})\b|\s+##\s+|$)",
            re.IGNORECASE,
        )
        details_by_service: dict[str, tuple[str, str]] = {}
        for chunk in chunks:
            for match in section_pattern.finditer(chunk.content):
                name = match.group("name").title()
                detail = cls._plain_text(match.group("body"))
                if detail:
                    detail = re.sub(r"\s+-\s+", "; ", detail)
                    existing = details_by_service.get(name)
                    if existing is None or len(detail) > len(existing[0]):
                        details_by_service[name] = (
                            detail[:520].rstrip(" ,;"),
                            f"{chunk.filename}#chunk-{chunk.chunk_index}",
                        )
        if not details_by_service:
            return None
        summaries = [f"- **{name}:** {detail}" for name, (detail, _) in details_by_service.items()]
        citations = list(dict.fromkeys(citation for _, citation in details_by_service.values()))
        return (
            "Based on the uploaded document, All State RCM lists:\n"
            + "\n".join(summaries)
            + "\n\nSources: "
            + ", ".join(citations)
            + ".",
            citations,
        )

    @staticmethod
    def _grounded_answer(
        chunks: list[KnowledgeSearchChunk],
        citations: list[str],
    ) -> str:
        if not chunks:
            return "No relevant knowledge-base chunks were found."
        excerpts = [
            f"{KnowledgeService._plain_text(chunk.content)[:220]} [{citation}]"
            for chunk, citation in zip(chunks[:2], citations[:2])
        ]
        return "\n\n".join(excerpts)

    @staticmethod
    def _plain_text(content: str) -> str:
        without_headings = re.sub(r"(?m)^#{1,6}\s*", "", content)
        return re.sub(r"\s+", " ", without_headings).strip()
