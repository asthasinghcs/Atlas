from datetime import date

from config.news_sources import NEWS_SOURCES

from db.session import SessionLocal

from ingestion.rss_pipeline import ingest_feed

from trend_engine.snapshot_builder import build_daily_snapshot
from trend_engine.trend_detector import detect_trends

from reporting.growth_detector import detect_growth
from reporting.theme_detector import detect_themes
from reporting.theme_clustering import discover_themes


def run():

    db = SessionLocal()

    successful_sources = 0
    failed_sources = 0

    try:

        print("\n========== ATLAS INGESTION ==========\n")

        for source in NEWS_SOURCES:

            print(f"\n[{source['name']}]")

            try:

                ingest_feed(
                    source,
                    db
                )

                successful_sources += 1

            except Exception as error:

                failed_sources += 1

                print(f"FAILED : {source['name']}")
                print(f"Reason : {error}")

                continue

        print("\nRSS ingestion complete.")

        snapshot = build_daily_snapshot(db)

        print(
            f"Snapshot created for {snapshot['snapshot_date']}"
        )

        growth = detect_growth(db)

        trends = detect_trends(
            db,
            date.today()
        )

        themes = detect_themes(db)

        discovered = discover_themes(db)

        print()

        print(
            f"Sources OK      : {successful_sources}"
        )

        print(
            f"Sources Failed  : {failed_sources}"
        )

        print(
            f"Growth Signals  : {len(growth)}"
        )

        print(
            f"Trend Signals   : {len(trends)}"
        )

        print(
            f"Themes          : {len(themes)}"
        )

        print(
            f"Clusters        : {len(discovered)}"
        )

        print("\n========== COMPLETE ==========\n")

    finally:

        db.close()


if __name__ == "__main__":
    run()