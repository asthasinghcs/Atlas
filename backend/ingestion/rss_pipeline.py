import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from ingestion.documents import lock_document_writes, persist_document
from ingestion.rss_ingestor import fetch_rss_feed

logger = logging.getLogger(__name__)


@dataclass
class IngestionResult:
    created: int = 0
    skipped: int = 0
    failed: int = 0


def ingest_feed(source: dict, db: Session) -> IngestionResult:
    result = IngestionResult()
    for article in fetch_rss_feed(source):
        try:
            with db.begin():
                lock_document_writes(db)
                _, created = persist_document(db, article)
        except Exception:
            logger.exception("Document ingestion failed for feed %s", source["name"])
            result.failed += 1
            continue

        if created:
            result.created += 1
        else:
            result.skipped += 1

    return result
