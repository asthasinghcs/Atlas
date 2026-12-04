from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.write_access import require_write_token
from db.dependencies import get_db
from ingestion.documents import lock_document_writes, persist_document
from models.document import Document
from schemas.document import DocumentCreate
from schemas.document_response import DocumentResponse

router = APIRouter(prefix="/documents", tags=["Documents"])
Database = Annotated[Session, Depends(get_db)]


@router.get("/", response_model=list[DocumentResponse])
def get_documents(
    db: Database,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    before_id: Annotated[int | None, Query(gt=0)] = None,
):
    statement = select(Document).order_by(Document.id.desc()).limit(limit)
    if before_id is not None:
        statement = statement.where(Document.id < before_id)
    return db.scalars(statement).all()


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(document_id: int, db: Database):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(404, "Document not found")
    return document


@router.post("/", dependencies=[Depends(require_write_token)], status_code=201)
def create_document(data: DocumentCreate, db: Database, response: Response):
    with db.begin():
        lock_document_writes(db)
        document, created = persist_document(db, data)
        document_id = document.id

    if not created:
        response.status_code = 200
    return {
        "id": document_id,
        "created": created,
        "message": "Document created successfully" if created else "Document already exists",
    }
