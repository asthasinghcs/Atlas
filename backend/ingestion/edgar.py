from argparse import ArgumentParser
from dataclasses import dataclass, replace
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
    AIRCRAFT_CHANNEL, BEVERAGE_CHANNEL, BOEING, COCA_COLA, COKE_CONSOLIDATED, KINIKSA,
    PHARMA_CHANNEL, REGENERON, SOUTHWEST,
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
    regulator_context: bool = False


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


_CROSS_SECTOR_PILOTS = (
    FilingPilot(
        "edgar-commercial-aircraft", "Commercial aircraft supply", (SOUTHWEST, BOEING),
        AIRCRAFT_CHANNEL, BOEING.name,
        "Which airline discloses reliance on Boeing for its aircraft fleet?",
        "A disruption in aircraft deliveries could constrain fleet availability or growth.",
        "The disruption overlaps scheduled deliveries and the operator cannot offset it through its existing fleet.",
        "The filings do not establish the size or duration of an interruption.",
    ),
    FilingPilot(
        "edgar-beverages", "Beverage supply", (COKE_CONSOLIDATED, COCA_COLA),
        BEVERAGE_CHANNEL, COCA_COLA.name,
        "Which bottler discloses sole sourcing for Coca-Cola products or ingredients?",
        "A supply interruption could limit the bottler's ability to produce or distribute affected products.",
        "The interruption affects products or ingredients covered by the bottler's disclosed arrangements.",
        "The filing does not establish how much inventory or alternative capacity is available.",
    ),
    FilingPilot(
        "edgar-biopharma", "Biopharma manufacturing", (KINIKSA, REGENERON),
        PHARMA_CHANNEL, REGENERON.name,
        "Which marketed medicine depends on a named drug-substance manufacturer?",
        "A disruption could constrain supply while the intended replacement is being qualified.",
        "Available inventory and approved sources cannot cover the interruption.",
        "The filing does not establish when the replacement will receive all required approvals.",
    ),
)

_V2_PILOTS = _PILOTS + (
    replace(_CROSS_SECTOR_PILOTS[0], regulator_context=True),
    *_CROSS_SECTOR_PILOTS[1:],
)

# Reviewed excerpt from the FAA's September 26, 2025 statement.
_FAA_CERTIFICATION = FilingSource(
    key="faa-boeing-airworthiness-2025-09-26",
    title="FAA statement on Boeing airworthiness certificates",
    source="Federal Aviation Administration",
    source_type="Regulator statement",
    url="https://www.faa.gov/newsroom/faa-statement-boeing-airworthiness-certificates",
    published_at=datetime(2025, 9, 26, tzinfo=timezone.utc),
    content="Boeing and the FAA will issue airworthiness certificates on alternating weeks.",
)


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

    referenced_sources = {claim.evidence[0].source: sources[claim.evidence[0].source] for claim in claims}
    if pilot.regulator_context and fiscal_year == 2025:
        for claim in claims:
            if (claim.consumer, claim.supplier) == (SOUTHWEST.name, BOEING.name):
                claim.evidence.append(EvidenceInput(
                    source=_FAA_CERTIFICATION.key, start=0, end=len(_FAA_CERTIFICATION.content),
                    locator="FAA statement · certification schedule", stance="qualifies",
                    note=(
                        "The regulator describes how it shares certification for some 737 MAX and 787 aircraft. "
                        "This supplies context about deliveries and does not establish Southwest's fleet sourcing."
                    ),
                ))
                referenced_sources[_FAA_CERTIFICATION.key] = _FAA_CERTIFICATION

    return FilingInvestigation(
        slug=f"{pilot.slug_prefix}-{fiscal_year}",
        title=f"{pilot.title} in FY {fiscal_year} filings",
        as_of=max(filing.filed for filing in cohort),
        anchor=pilot.anchor,
        question=pilot.question,
        hypothesis=pilot.hypothesis,
        assumptions=[pilot.assumption],
        unknowns=[pilot.unknown, "Coverage is limited to named suppliers and supported wording in the pilot filings."],
        sources=list(referenced_sources.values()),
        dependencies=claims,
    )


def import_industry(
    db: Session, client: EdgarClient, fiscal_year: int, *, pilots: tuple[FilingPilot, ...] | None = None,
) -> ImportResult:
    pilots = _PILOTS if pilots is None else pilots
    issuers = dict.fromkeys(issuer for pilot in pilots for issuer in pilot.issuers)
    filings = [client.discover(issuer, fiscal_year) for issuer in issuers]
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
    for pilot in pilots:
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

        for investigation in investigations:
            for source in investigation.sources:
                if source.key not in documents:
                    document, _ = persist_document(db, source, extract=False, versioned=True)
                    documents[source.key] = document.id

        revisions = {
            investigation.slug: save_case(db, investigation, origin="edgar", documents=documents)
            for investigation in investigations
        }
    return ImportResult(
        len(filings), created, sum(len(item.dependencies) for item in investigations), revisions,
    )


def main():
    parser = ArgumentParser(description="Import annual SEC filings for the Atlas research cohort")
    parser.add_argument("--fiscal-year", type=int, required=True)
    parser.add_argument("--cohort", choices=("v1", "v2", "semiconductors", "cross-sector"), default="v2")
    args = parser.parse_args()
    if not 1000 <= args.fiscal_year <= date.today().year:
        parser.error("fiscal year must be a four-digit year ending by today")
    try:
        with requests.Session() as session, SessionLocal() as db:
            client = EdgarClient(session, os.getenv("ATLAS_SEC_USER_AGENT", ""))
            cohorts = {
                "v1": _PILOTS + _CROSS_SECTOR_PILOTS,
                "v2": _V2_PILOTS,
                "semiconductors": _PILOTS,
                "cross-sector": _CROSS_SECTOR_PILOTS,
            }
            result = import_industry(db, client, args.fiscal_year, pilots=cohorts[args.cohort])
    except (ValueError, requests.RequestException) as error:
        parser.exit(1, f"EDGAR import failed: {error}\n")

    print(f"{result.filings} filings indexed, {result.new_filings} new, "
          f"{result.dependencies} cited dependencies")
    for slug, revision in result.revisions.items():
        print(f"Open /?case={slug}&revision={revision}")


if __name__ == "__main__":
    main()
