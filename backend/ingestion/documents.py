from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from extraction.entity_extractor import extract_entities
from models.document import Document
from models.document_entity import DocumentEntity
from models.entity import Entity
from schemas.document import DocumentCreate

# Shared by the API, feed worker, and research importer.
_DOCUMENT_WRITE_LOCK = 596084986


def lock_document_writes(db: Session):
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _DOCUMENT_WRITE_LOCK})
    elif dialect == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))


def find_entity(db: Session, name: str, entity_type: str) -> Entity:
    entity = db.scalar(
        select(Entity).where(Entity.name == name, Entity.entity_type == entity_type)
        .order_by(Entity.id).limit(1)
    )
    if entity is None:
        entity = Entity(name=name, entity_type=entity_type)
        db.add(entity)
        db.flush()
    return entity


def persist_document(
    db: Session, data: DocumentCreate, *, extract: bool = True, versioned: bool = False
) -> tuple[Document, bool]:
    """Store a document and its entity links inside the caller's write transaction."""
    url = str(data.url) if data.url else None
    published_at = data.published_at.replace(tzinfo=None) if data.published_at else None
    if url is not None:
        match = select(Document).where(Document.url == url)
        if versioned:
            match = match.where(
                Document.content == data.content,
                Document.title == data.title,
                Document.source == data.source,
                Document.source_type == data.source_type,
                Document.published_at == published_at,
            )
        existing = db.scalar(match.order_by(Document.id).limit(1))
        if existing is not None:
            return existing, False

    document = Document(
        **data.model_dump(include={"title", "content", "source", "source_type"}),
        published_at=published_at,
        url=url,
        ingested_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db.add(document)
    db.flush()
    if extract:
        identities = {
            (item["name"], item["entity_type"]) for item in extract_entities(data.content)
        }
        for name, entity_type in sorted(identities):
            entity = find_entity(db, name, entity_type)
            db.add(DocumentEntity(document_id=document.id, entity_id=entity.id))

    return document, True
