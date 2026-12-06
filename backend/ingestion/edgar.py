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
from ingestion.edgar_client import MAX_TEXT_CHARS, EdgarClient, EdgarError, Filing, Issuer
from models.document import Document
from models.document_entity import DocumentEntity
from models.edgar import EdgarFiling
from research.edgar_dependencies import (
    AMBARELLA, AMD, ANALOG_DEVICES, ASML, ASTERA_LABS, BROADCOM, CIRRUS_LOGIC, CREDO,
    EUV_CHANNEL, FOUNDRY_CHANNEL, GCT, GSI_TECHNOLOGY, INTEL, LAM, MARVELL, MAXLINEAR,
    MICROCHIP, NAVITAS, NVIDIA, ONSEMI, OPTICS_SUPPLIER, PERASO, POWER_INTEGRATIONS,
    QUALCOMM, SITIME, TSMC, VALENS,
    ALLEGRO, AMBIQ, IMPINJ, INDIE, QUICKLOGIC, SILICON_MOTION,
    extract_dependencies,
)
from research.import_case import save_case
from schemas.research import DependencyInput, EvidenceInput, ResearchImport, ResearchSource


class FilingSource(ResearchSource):
    content: Annotated[str, StringConstraints(min_length=1, max_length=MAX_TEXT_CHARS)]


class FilingInvestigation(ResearchImport):
    sources: Annotated[list[FilingSource], Field(min_length=1, max_length=30)]


@dataclass(frozen=True)
class FilingPilot:
    slug_prefix: str
    title: str
    issuers: tuple[Issuer, ...]
    channel: str
    anchor: str
    question: str
    hypothesis: str
    assumption: str
    unknown: str


_PILOTS = (
    FilingPilot(
        slug_prefix="edgar-euv",
        title="EUV supply dependencies",
        issuers=(ASML, INTEL, LAM),
        channel=EUV_CHANNEL,
        anchor=OPTICS_SUPPLIER,
        question="Which named EUV supply dependencies do these annual filings disclose?",
        hypothesis=(
            "If a disruption reaches the same lithography product channel, "
            "follow the disclosed dependencies to investigate downstream exposure."
        ),
        assumption="Any interruption lasts long enough to affect delivery and overlaps the relevant equipment programs.",
        unknown="The filings do not establish the timing, probability, or magnitude of a disruption.",
    ),
    FilingPilot(
        slug_prefix="edgar-wafer-foundry",
        title="Wafer foundry dependencies",
        issuers=(
            AMD, NVIDIA, TSMC, ANALOG_DEVICES, BROADCOM, QUALCOMM, PERASO,
            AMBARELLA, CIRRUS_LOGIC, GSI_TECHNOLOGY, MAXLINEAR, MARVELL,
            ASTERA_LABS, CREDO, GCT, POWER_INTEGRATIONS, ONSEMI,
            NAVITAS, SITIME, VALENS, MICROCHIP,
            INDIE, SILICON_MOTION, AMBIQ, ALLEGRO, QUICKLOGIC, IMPINJ,
        ),
        channel=FOUNDRY_CHANNEL,
        anchor=TSMC.name,
        question="Which companies report using TSMC and other named foundries, and for which wafers?",
        hypothesis="A foundry interruption may affect customers within the product and process scopes disclosed in their filings.",
        assumption="A disruption overlaps the named wafer programs and outlasts any available capacity buffers.",
        unknown="The filings give no basis for assuming that one named foundry can substitute for another.",
    ),
)


@dataclass(frozen=True)
class ImportResult:
    filings: int
    new_filings: int
    dependencies: int
    revisions: dict[str, int]


def build_investigation(
    pilot: FilingPilot, filings: list[Filing], sources: dict[str, FilingSource], fiscal_year: int,
) -> FilingInvestigation | None:
    cohort = [filing for filing in filings if filing.issuer in pilot.issuers]
    claims = []
    for filing in cohort:
        source = sources[filing.accession]
        for dependency in extract_dependencies(filing.issuer, source.content, fiscal_year=fiscal_year):
            if dependency.channel != pilot.channel:
                continue
            evidence = [EvidenceInput(
                source=source.key, start=dependency.start, end=dependency.end,
                locator=f"EDGAR {filing.accession} · normalized text line {dependency.line}",
                stance="supports",
                note="Atlas matched this first-party disclosure using a scoped named-supplier rule.",
            )]
            if passage := dependency.qualification:
                evidence.append(EvidenceInput(
                    source=source.key, start=passage.start, end=passage.end,
                    locator=f"EDGAR {filing.accession} · normalized text line {passage.line}",
                    stance="qualifies",
                    note="The filing also discloses a limit on this relationship.",
                ))
            claims.append(DependencyInput(
                consumer=dependency.consumer, supplier=dependency.supplier, scope=dependency.scope,
                state="reported", channel=pilot.channel, evidence=evidence,
            ))
    if not claims:
        return None

    return FilingInvestigation(
        slug=f"{pilot.slug_prefix}-{fiscal_year}",
        title=f"{pilot.title} in FY {fiscal_year} filings",
        as_of=max(filing.filed for filing in cohort),
        anchor=pilot.anchor,
        question=pilot.question,
        hypothesis=pilot.hypothesis,
        assumptions=[pilot.assumption],
        unknowns=[pilot.unknown, "Coverage is limited to named suppliers and supported wording in the pilot filings."],
        sources=[sources[key] for key in dict.fromkeys(claim.evidence[0].source for claim in claims)],
        dependencies=claims,
    )


def import_industry(db: Session, client: EdgarClient, fiscal_year: int) -> ImportResult:
    filings = [client.discover(issuer, fiscal_year) for pilot in _PILOTS for issuer in pilot.issuers]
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
    investigations = []
    for pilot in _PILOTS:
        investigation = build_investigation(pilot, filings, sources, fiscal_year)
        if investigation is not None:
            investigations.append(investigation)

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

        revisions = {
            investigation.slug: save_case(db, investigation, origin="edgar", documents=documents)
            for investigation in investigations
        }
    return ImportResult(
        len(filings), created, sum(len(item.dependencies) for item in investigations), revisions,
    )


def main():
    parser = ArgumentParser(description="Import annual SEC filings for the semiconductor supply-chain pilot")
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
    for slug, revision in result.revisions.items():
        print(f"Open /?case={slug}&revision={revision}")


if __name__ == "__main__":
    main()
