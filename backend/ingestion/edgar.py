from argparse import ArgumentParser
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
import os
from typing import Annotated

from pydantic import Field, StringConstraints
import requests
from sqlalchemy import select
from sqlalchemy.orm import Session

from db.session import SessionLocal
from ingestion.documents import find_entity, lock_document_writes, persist_document
from ingestion.edgar_client import MAX_TEXT_CHARS, EdgarClient, EdgarError
from models.document import Document
from models.document_entity import DocumentEntity
from models.edgar import EdgarFiling
from research.edgar_dependencies import CHANNEL, ISSUERS, OPTICS_SUPPLIER, extract_dependency
from research.import_case import save_case
from schemas.research import DependencyInput, EvidenceInput, ResearchImport, ResearchSource


class FilingSource(ResearchSource):
    content: Annotated[str, StringConstraints(min_length=1, max_length=MAX_TEXT_CHARS)]


class FilingInvestigation(ResearchImport):
    sources: Annotated[list[FilingSource], Field(min_length=1, max_length=30)]


@dataclass(frozen=True)
class ImportResult:
    filings: int
    new_filings: int
    dependencies: int
    revision: int | None


def import_industry(db: Session, client: EdgarClient, fiscal_year: int) -> ImportResult:
    filings = [client.discover(issuer, fiscal_year) for issuer in ISSUERS]
    with db.begin():
        cached = dict(db.execute(
            select(EdgarFiling.accession, Document.content)
            .join(Document, Document.id == EdgarFiling.document_id)
            .where(EdgarFiling.accession.in_([filing.accession for filing in filings]))
        ).all())

    sources = {
        filing.accession: FilingSource(
            key=filing.accession,
            title=f"{filing.issuer.name} — Form {filing.issuer.annual_form}, FY {fiscal_year}",
            source=filing.issuer.name,
            source_type=f"SEC Form {filing.issuer.annual_form}",
            url=filing.url,
            published_at=datetime.combine(filing.filed, time.min, tzinfo=timezone.utc),
            content=cached[filing.accession] if filing.accession in cached else client.download(filing),
        )
        for filing in filings
    }
    claims = []
    for filing in filings:
        dependency = extract_dependency(filing.issuer, sources[filing.accession].content)
        if dependency is None:
            continue
        claims.append(DependencyInput(
            consumer=dependency.consumer, supplier=dependency.supplier, scope=dependency.scope,
            state="reported", channel=CHANNEL,
            evidence=[EvidenceInput(
                source=filing.accession, start=dependency.start, end=dependency.end,
                locator=f"EDGAR {filing.accession} · normalized text line {dependency.line}",
                stance="supports",
                note="Atlas matched this first-party disclosure using a scoped named-supplier rule.",
            )],
        ))

    investigation = None
    if claims:
        investigation = FilingInvestigation(
            slug=f"edgar-euv-{fiscal_year}",
            title=f"EUV supply dependencies in FY {fiscal_year} filings",
            as_of=max(filing.filed for filing in filings),
            anchor=OPTICS_SUPPLIER,
            question="Which named EUV supply dependencies do these annual filings disclose?",
            hypothesis="If a disruption reaches the same lithography product channel, follow the disclosed dependencies to investigate downstream exposure.",
            assumptions=["Any interruption lasts long enough to affect delivery and overlaps the relevant equipment programs."],
            unknowns=[
                "The filings do not establish the timing, probability, or magnitude of a disruption.",
                "Coverage is limited to named suppliers and supported wording in the pilot filings.",
            ],
            sources=[sources[claim.evidence[0].source] for claim in claims],
            dependencies=claims,
        )

    documents = {}
    created = 0
    with db.begin():
        lock_document_writes(db)
        for filing in filings:
            stored = db.get(EdgarFiling, filing.accession)
            if stored is None:
                document, _ = persist_document(db, sources[filing.accession], extract=False, versioned=True)
                db.add(EdgarFiling(
                    accession=filing.accession, cik=filing.issuer.cik, form=filing.issuer.annual_form,
                    filed=filing.filed, period=filing.period, document_id=document.id,
                ))
                entity = find_entity(db, filing.issuer.name, "Organization")
                link = db.scalar(select(DocumentEntity.id).where(
                    DocumentEntity.document_id == document.id, DocumentEntity.entity_id == entity.id,
                ).limit(1))
                if link is None:
                    db.add(DocumentEntity(document_id=document.id, entity_id=entity.id))
                created += 1
            else:
                if (stored.cik, stored.form, stored.filed, stored.period) != (
                    filing.issuer.cik, filing.issuer.annual_form, filing.filed, filing.period,
                ):
                    raise EdgarError(f"EDGAR changed metadata for accession {filing.accession}")
                document = db.get(Document, stored.document_id)
                if document.content != sources[filing.accession].content:
                    raise EdgarError(f"Conflicting document snapshots for accession {filing.accession}")
            documents[filing.accession] = document.id

        version = (
            save_case(db, investigation, origin="edgar", documents=documents)
            if investigation is not None else None
        )
    return ImportResult(len(filings), created, len(claims), version)


def main():
    parser = ArgumentParser(description="Import annual SEC filings for the EUV supply-chain pilot")
    parser.add_argument("--fiscal-year", type=int, required=True)
    args = parser.parse_args()
    if not 1000 <= args.fiscal_year <= date.today().year:
        parser.error("fiscal year must be a four-digit year ending by today")
    try:
        with requests.Session() as session, SessionLocal() as db:
            client = EdgarClient(session, os.getenv("ATLAS_SEC_USER_AGENT", ""))
            result = import_industry(db, client, args.fiscal_year)
    except (ValueError, requests.RequestException) as error:
        parser.exit(1, f"EDGAR import failed: {error}\n")

    print(f"{result.filings} filings indexed, {result.new_filings} new, "
          f"{result.dependencies} cited dependencies")
    if result.revision is not None:
        print(f"Open /?case=edgar-euv-{args.fiscal_year}&revision={result.revision}")


if __name__ == "__main__":
    main()
