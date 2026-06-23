import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.integrations.storage_provider import LocalStorageProvider
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.rag.chunking import chunk_text
from app.repositories.knowledge_repository import KnowledgeRepository
from app.schemas.knowledge import KnowledgeSearchRequest
from app.services.knowledge_service import KnowledgeService


class FixedEmbeddingProvider:
    model_name = "fixed-test"

    def embed(self, text: str) -> list[float]:
        return [1.0, 0.0] if "billing" in text.lower() else [0.0, 1.0]


def add_document(database: Session, filename: str, source_type: str) -> KnowledgeDocument:
    document = KnowledgeDocument(
        filename=filename,
        source_type=source_type,
        storage_path=f"/tmp/{filename}",
        status="processed",
    )
    database.add(document)
    database.commit()
    database.refresh(document)
    return document


def add_chunk(
    database: Session, document: KnowledgeDocument, content: str, embedding: list[float], index: int
) -> KnowledgeChunk:
    chunk = KnowledgeChunk(
        document_id=document.id,
        content=content,
        metadata_json={
            "chunk_index": index,
            "filename": document.filename,
            "source_type": document.source_type,
        },
        embedding=embedding,
    )
    database.add(chunk)
    database.commit()
    database.refresh(chunk)
    return chunk


def test_chunking_preserves_overlap_configuration() -> None:
    chunks = chunk_text(
        "alpha beta gamma delta epsilon zeta eta theta",
        chunk_size=20,
        chunk_overlap=6,
    )

    assert len(chunks) >= 2
    assert chunks[0].index == 0
    assert chunks[1].index == 1
    assert "delta" in chunks[0].content or "delta" in chunks[1].content


def test_embedding_storage_and_retrieval_ranking(database: Session) -> None:
    billing_document = add_document(database, "billing-guide.txt", "txt")
    policy_document = add_document(database, "policy-guide.md", "md")
    billing_chunk = add_chunk(database, billing_document, "billing workflow", [1.0, 0.0], 0)
    add_chunk(database, policy_document, "approval policy", [0.0, 1.0], 0)

    ranked = KnowledgeRepository(database).search(
        [1.0, 0.0], top_k=2, document_id=None, source_type=None
    )

    assert ranked[0][0].id == billing_chunk.id
    assert ranked[0][0].embedding == [1.0, 0.0]


def test_small_collection_retrieval_returns_candidates(database: Session) -> None:
    document = add_document(database, "small-collection.txt", "txt")
    add_chunk(database, document, "medical billing services", [1.0, 0.0], 0)

    ranked = KnowledgeRepository(database).search(
        [1.0, 0.0], top_k=5, document_id=None, source_type=None
    )

    assert len(ranked) == 1
    assert ranked[0][0].document_id == document.id


def test_metadata_filtering_and_grounded_source_citations(database: Session) -> None:
    billing_document = add_document(database, "billing-guide.txt", "txt")
    policy_document = add_document(database, "policy-guide.md", "md")
    add_chunk(database, billing_document, "billing operations workflow", [1.0, 0.0], 0)
    add_chunk(database, policy_document, "approval policy controls", [0.0, 1.0], 2)
    service = KnowledgeService(database, embeddings=FixedEmbeddingProvider())

    result = service.search(KnowledgeSearchRequest(query="billing", top_k=5, source_type="txt"))

    assert [chunk.filename for chunk in result.chunks] == ["billing-guide.txt"]
    assert result.citations == ["billing-guide.txt#chunk-0"]
    assert "[billing-guide.txt#chunk-0]" in result.answer
    assert "policy-guide.md" not in result.answer


def test_local_upload_ingests_text_and_agent_returns_real_chunk_citation(
    client: TestClient,
    database: Session,
    admin_headers: dict[str, str],
    tmp_path: Path,
) -> None:
    storage = LocalStorageProvider(str(tmp_path))
    user_id = uuid.UUID(client.get("/auth/me", headers=admin_headers).json()["id"])
    document = KnowledgeService(database, storage=storage).upload(
        filename="approval-guide.txt",
        content=b"Approval policy requires reviewer approval before outreach is sent.",
        user_id=user_id,
    )
    assert document.status == "processed"

    response = client.post(
        "/agent/chat",
        json={"user_query": "search the knowledge policy for approval requirements"},
        headers=admin_headers,
    )

    assert response.status_code == 200
    tool_result = response.json()["tool_results"][0]
    assert tool_result["citations"]
    assert tool_result["citations"][0].startswith("approval-guide.txt#chunk-")


def test_general_services_question_uses_knowledge_answer_directly(
    client: TestClient,
    database: Session,
    admin_headers: dict[str, str],
    tmp_path: Path,
) -> None:
    storage = LocalStorageProvider(str(tmp_path))
    user_id = uuid.UUID(client.get("/auth/me", headers=admin_headers).json()["id"])
    KnowledgeService(database, storage=storage).upload(
        filename="all-state-rcm.txt",
        content=(
            b"All State RCM provides medical billing, claims submission, denial management, "
            b"payment posting, and revenue-cycle reporting services."
        ),
        user_id=user_id,
    )

    response = client.post(
        "/agent/chat",
        json={"user_query": "What medical billing services does All State RCM provide?"},
        headers=admin_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert "claims submission" in body["final_response"]
    assert body["tool_results"][0]["citations"] == ["all-state-rcm.txt#chunk-0"]


def test_service_query_returns_compact_grounded_heading_summary(database: Session) -> None:
    document = add_document(database, "services.md", "md")
    add_chunk(
        database,
        document,
        "### Medical Billing Eligibility checks. ### Denial Management Claim correction.",
        [1.0, 0.0],
        0,
    )
    service = KnowledgeService(database, embeddings=FixedEmbeddingProvider())

    result = service.search(KnowledgeSearchRequest(query="What services do you provide?"))

    assert result.answer.startswith("Based on the uploaded document")
    assert "Medical Billing" in result.answer
    assert "Denial Management" in result.answer
    assert "###" not in result.answer
    assert result.answer.count("Medical Billing") == 1
    assert result.citations == ["services.md#chunk-0"]


def test_service_summary_uses_neighbouring_chunks_from_the_same_document(database: Session) -> None:
    document = add_document(database, "full-services.md", "md")
    add_chunk(
        database,
        document,
        "### Medical Billing Eligibility verification and claims submission.",
        [1.0, 0.0],
        0,
    )
    add_chunk(
        database,
        document,
        "### Provider Credentialing Payer contracting and CAQH profile maintenance.",
        [0.0, 1.0],
        1,
    )
    service = KnowledgeService(database, embeddings=FixedEmbeddingProvider())

    result = service.search(KnowledgeSearchRequest(query="What services do you provide?", top_k=1))

    assert "Medical Billing" in result.answer
    assert "Provider Credentialing" in result.answer
    assert result.citations == ["full-services.md#chunk-0", "full-services.md#chunk-1"]
