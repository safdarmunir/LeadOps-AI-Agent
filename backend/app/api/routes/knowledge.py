import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, require_roles
from app.models.user import User, UserRole
from app.schemas.knowledge import (
    KnowledgeDocumentDetail,
    KnowledgeDocumentRead,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from app.services.audit_service import AuditService
from app.services.knowledge_service import KnowledgeService

router = APIRouter(prefix="/knowledge", tags=["knowledge"])
DatabaseSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
KnowledgeAdmin = Annotated[User, Depends(require_roles(UserRole.ADMIN))]


@router.post("/upload", response_model=KnowledgeDocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: Annotated[UploadFile, File(...)],
    database: DatabaseSession,
    user: KnowledgeAdmin,
) -> KnowledgeDocumentRead:
    document = KnowledgeService(database).upload(
        filename=file.filename or "unnamed.txt",
        content=await file.read(),
        user_id=user.id,
    )
    AuditService(database).log(
        user_id=user.id,
        action="knowledge.uploaded",
        entity_type="knowledge_document",
        entity_id=document.id,
        commit=True,
    )
    return document


@router.get("/documents", response_model=list[KnowledgeDocumentRead])
def list_documents(database: DatabaseSession, _: CurrentUser) -> list[KnowledgeDocumentRead]:
    return KnowledgeService(database).list_documents()


@router.get("/documents/{document_id}", response_model=KnowledgeDocumentDetail)
def get_document(
    document_id: uuid.UUID, database: DatabaseSession, _: CurrentUser
) -> KnowledgeDocumentDetail:
    return KnowledgeService(database).get_document(document_id)


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: uuid.UUID, database: DatabaseSession, user: KnowledgeAdmin
) -> Response:
    KnowledgeService(database).delete_document(document_id)
    AuditService(database).log(
        user_id=user.id,
        action="knowledge.deleted",
        entity_type="knowledge_document",
        entity_id=document_id,
        commit=True,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/search", response_model=KnowledgeSearchResponse)
def search_knowledge(
    payload: KnowledgeSearchRequest,
    database: DatabaseSession,
    _: CurrentUser,
) -> KnowledgeSearchResponse:
    return KnowledgeService(database).search(payload)
