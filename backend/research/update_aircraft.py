"""Publish the reviewed Q3 2026 aviation follow-up from full SEC filings."""
from argparse import ArgumentParser
from datetime import date, datetime, time, timezone
import os
import re

import requests
from sqlalchemy import select
from sqlalchemy.orm import Session

from db.session import SessionLocal
from ingestion.documents import lock_document_writes, persist_document
from ingestion.edgar import FilingInvestigation, FilingSource
from ingestion.edgar_client import EdgarClient, EdgarError, Filing
from models import Document
from models.research import ResearchRevision
from research.edgar_dependencies import BOEING, SOUTHWEST
from research.import_case import save_case
from research.read import read_case
from schemas.research import DependencyInput, EvidenceInput

SLUG = "edgar-commercial-aircraft-2025"
PERIOD = date(2026, 9, 30)
BOEING_REPORT = Filing(BOEING, "0001628280-26-067508", date(2026, 10, 27), PERIOD, "ba-20260930.htm")
SOUTHWEST_REPORT = Filing(SOUTHWEST, "0000092380-26-000107", date(2026, 10, 22), PERIOD, "luv-20260930.htm")
PASSAGES = {
    BOEING_REPORT: (
        "We continue to work toward stabilizing production at 47 per month and now expect to stabilize in 2027.",
        "Boeing says the 47-per-month production rate has yet to stabilize. The stated timing is its expectation.",
    ),
    SOUTHWEST_REPORT: (
        "the timing and quantity of future aircraft deliveries remain dependent on Boeing's production and delivery schedule.",
        "Southwest says its delivery timing and quantities still depend on Boeing's schedule.",
    ),
}


def _follow_up(filing: Filing, content: str) -> tuple[FilingSource, EvidenceInput]:
    passage, note = PASSAGES[filing]
    pattern = r"[ \n]+".join(re.escape(word) for word in passage.split())
    matches = list(re.finditer(pattern, content))
    if len(matches) != 1:
        raise EdgarError(f"Expected one reviewed passage in {filing.accession}, found {len(matches)}")
    match = matches[0]
    line = 1 + content.count("\n", 0, match.start())
    source = FilingSource(
        key=filing.accession, title=f"{filing.issuer.name} — Form 10-Q, Q3 2026",
        source=filing.issuer.name, source_type="SEC Form 10-Q", url=filing.url,
        published_at=datetime.combine(filing.filed, time.min, tzinfo=timezone.utc), content=content,
    )
    return source, EvidenceInput(
        source=source.key, start=match.start(), end=match.end(), stance="qualifies", note=note,
        locator=f"EDGAR {filing.accession} · normalized text line {line}",
    )


def update_aircraft(db: Session, client: EdgarClient) -> int:
    follow_ups = [_follow_up(filing, client.download(filing)) for filing in PASSAGES]
    with db.begin():
        lock_document_writes(db)
        baseline = db.scalar(select(ResearchRevision.version).where(
            ResearchRevision.case_slug == SLUG, ResearchRevision.as_of < SOUTHWEST_REPORT.filed,
        ).order_by(ResearchRevision.version.desc()).limit(1))
        record = read_case(db, SLUG, baseline) if baseline is not None else None
        if record is None or len(record.dependencies) != 1:
            raise EdgarError("Import the v2 aviation investigation before applying the follow-up")
        dependency = record.dependencies[0]
        if (dependency.consumer, dependency.supplier) != (SOUTHWEST.name, BOEING.name) or not any(
            item.publisher == "Federal Aviation Administration" for item in dependency.evidence
        ):
            raise EdgarError("The aviation baseline must include the reviewed Southwest and FAA evidence")

        sources = {}
        documents = {}
        evidence = []
        for item in dependency.evidence:
            document = db.get(Document, item.document_id)
            key = f"document-{document.id}"
            sources[key] = FilingSource(
                key=key, title=document.title, source=document.source, source_type=document.source_type,
                url=document.url, published_at=item.published_at, content=document.content,
            )
            documents[key] = document.id
            evidence.append(EvidenceInput(
                source=key, start=item.excerpt_start, end=item.excerpt_end,
                locator=item.locator, stance=item.stance, note=item.note,
            ))
        for source, citation in follow_ups:
            sources[source.key] = source
            evidence.append(citation)
            document, _ = persist_document(db, source, extract=False, versioned=True)
            documents[source.key] = document.id
        data = FilingInvestigation(
            slug=SLUG, title=record.title, as_of=BOEING_REPORT.filed, anchor=record.anchor,
            question=record.question,
            hypothesis="Southwest's reliance on Boeing remains a fleet-planning exposure while Boeing works to stabilize the higher 737 production rate. A ramp may ease the constraint if it turns into deliveries to Southwest.",
            assumptions=[
                "Production gains must translate into deliveries on Southwest's schedule.",
                "Existing fleet capacity can absorb only some changes in the delivery schedule.",
            ],
            unknowns=[
                "Boeing expects stabilization in 2027. The filings do not establish when the rate will hold or how many aircraft Southwest will receive.",
            ],
            dependencies=[DependencyInput(
                consumer=dependency.consumer, supplier=dependency.supplier, channel=dependency.channel,
                scope=dependency.scope, state=dependency.state, evidence=evidence,
            )],
            sources=list(sources.values()),
        )
        return save_case(db, data, origin="edgar", documents=documents)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        with requests.Session() as http, SessionLocal() as db:
            version = update_aircraft(db, EdgarClient(http, os.getenv("ATLAS_SEC_USER_AGENT", "")))
    except (ValueError, requests.RequestException) as error:
        parser.exit(1, f"Aviation update failed: {error}\n")
    print(f"Open /?case={SLUG}&revision={version}")


if __name__ == "__main__":
    main()
