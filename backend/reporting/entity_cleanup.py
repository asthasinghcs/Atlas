from sqlalchemy import delete, exists, select
from sqlalchemy.orm import Session

from ingestion.documents import lock_document_writes
from models.document_entity import DocumentEntity
from models.entity import Entity
from models.research import Dependency, ResearchRevision

BAD_TERMS = {"Premium", "Run", "Overall", "Reviews", "Guarantees", "Pros", "Cons", "Send", "Finds"}


def cleanup_entities(db: Session) -> int:
    with db.begin():
        lock_document_writes(db)
        statement = delete(Entity).where(
            Entity.name.in_(BAD_TERMS),
            ~exists(select(DocumentEntity.id).where(DocumentEntity.entity_id == Entity.id)),
            ~exists(select(ResearchRevision.id).where(ResearchRevision.anchor_id == Entity.id)),
            ~exists(select(Dependency.id).where(
                (Dependency.consumer_id == Entity.id) | (Dependency.supplier_id == Entity.id)
            )),
        )
        removed = db.execute(statement).rowcount
    return removed
