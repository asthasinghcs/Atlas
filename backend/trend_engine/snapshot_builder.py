from datetime import datetime, timezone

from sqlalchemy import delete, distinct, func, select
from sqlalchemy.orm import Session

from ingestion.documents import lock_document_writes
from models.document import Document
from models.document_entity import DocumentEntity
from models.trend_snapshot import TrendSnapshot
from reporting.entity_intelligence import build_entity_intelligence


def build_daily_snapshot(db: Session):
    today = datetime.now(timezone.utc).date()
    with db.begin():
        lock_document_writes(db)
        rankings = build_entity_intelligence(db)
        timestamp = func.coalesce(Document.published_at, Document.ingested_at)
        source_stats = {
            row.entity_id: row
            for row in db.execute(
                select(
                    DocumentEntity.entity_id,
                    func.count(distinct(Document.id)).label("articles"),
                    func.count(distinct(Document.source)).label("sources"),
                    func.min(timestamp).label("first_seen"),
                    func.max(timestamp).label("last_seen"),
                )
                .join(Document, Document.id == DocumentEntity.document_id)
                .group_by(DocumentEntity.entity_id)
            )
        }
        db.execute(delete(TrendSnapshot).where(TrendSnapshot.snapshot_date == today))
        for entity in rankings:
            stats = source_stats.get(entity["id"])
            db.add(TrendSnapshot(
                snapshot_date=today,
                entity_name=entity["entity"],
                entity_type=entity["entity_type"],
                mentions=entity["mentions"],
                influence_score=entity["influence_score"],
                relationship_count=entity["unique_connections"],
                article_count=stats.articles if stats else 0,
                source_count=stats.sources if stats else 0,
                first_seen=stats.first_seen if stats else None,
                last_seen=stats.last_seen if stats else None,
            ))

    return {"snapshot_date": today, "entities_saved": len(rankings)}
