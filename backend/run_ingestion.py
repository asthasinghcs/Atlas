import logging

from config.news_sources import NEWS_SOURCES
from db.session import SessionLocal
from ingestion.rss_pipeline import ingest_feed
from trend_engine.snapshot_builder import build_daily_snapshot

logger = logging.getLogger(__name__)


def run() -> int:
    failures = 0
    with SessionLocal() as db:
        for source in NEWS_SOURCES:
            try:
                result = ingest_feed(source, db)
            except Exception:
                logger.exception("Could not load feed %s", source["name"])
                failures += 1
                continue

            failures += result.failed
            logger.info(
                "%s: %s new, %s existing, %s failed",
                source["name"], result.created, result.skipped, result.failed,
            )

        snapshot = build_daily_snapshot(db)
        logger.info("Saved %s entity metrics for %s", snapshot["entities_saved"], snapshot["snapshot_date"])

    return int(bool(failures))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(run())
