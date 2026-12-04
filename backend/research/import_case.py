from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from db.session import SessionLocal
from ingestion.documents import find_entity, lock_document_writes, persist_document
from models.research import Dependency, DependencyEvidence, ResearchCase, ResearchRevision
from schemas.research import ResearchImport


def import_case(db: Session, data: ResearchImport) -> int:
    with db.begin():
        lock_document_writes(db)
        return save_case(db, data)


def save_case(
    db: Session, data: ResearchImport, *, origin: str = "analyst",
    documents: dict[str, int] | None = None,
) -> int:
    """Save a revision inside the caller's locked write transaction."""
    serialized = data.model_dump_json()
    fingerprint_input = serialized if origin == "analyst" else f"{origin}:{serialized}"
    fingerprint = sha256(fingerprint_input.encode()).hexdigest()
    existing = db.scalar(
        select(ResearchRevision.version).where(
            ResearchRevision.case_slug == data.slug, ResearchRevision.fingerprint == fingerprint,
        )
    )
    if existing is not None:
        return existing

    last = db.scalar(
        select(ResearchRevision).where(ResearchRevision.case_slug == data.slug)
        .order_by(ResearchRevision.version.desc()).limit(1)
    )
    if last and data.as_of < last.as_of:
        raise ValueError("A new revision cannot predate the latest revision")
    if last is None:
        db.add(ResearchCase(slug=data.slug))
        db.flush()

    names = {data.anchor}
    for dependency in data.dependencies:
        names.update((dependency.consumer, dependency.supplier))
    entities = {name: find_entity(db, name, "Organization").id for name in sorted(names)}
    if documents is None:
        documents = {}
        for source in data.sources:
            document, _ = persist_document(db, source, extract=False, versioned=True)
            documents[source.key] = document.id

    version = last.version + 1 if last else 1
    revision = ResearchRevision(
        case_slug=data.slug, version=version, fingerprint=fingerprint, origin=origin,
        anchor_id=entities[data.anchor],
        **data.model_dump(include={"as_of", "title", "question", "hypothesis", "assumptions", "unknowns"}),
    )
    db.add(revision)
    db.flush()

    for item in data.dependencies:
        dependency = Dependency(
            revision_id=revision.id, consumer_id=entities[item.consumer],
            supplier_id=entities[item.supplier], scope=item.scope, channel=item.channel, state=item.state,
        )
        dependency.evidence = [
            DependencyEvidence(
                document_id=documents[entry.source], excerpt_start=entry.start,
                excerpt_end=entry.end, locator=entry.locator, stance=entry.stance, note=entry.note,
            )
            for entry in item.evidence
        ]
        db.add(dependency)

    return version

def main():
    parser = ArgumentParser(description="Import a reviewed Atlas investigation revision")
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        with args.path.open("rb") as source:
            payload = source.read(4_000_001)
        if len(payload) > 4_000_000:
            raise ValueError("Research import exceeds the 4 MB limit")
        data = ResearchImport.model_validate_json(payload)
        with SessionLocal() as db:
            version = import_case(db, data)
    except ValidationError as error:
        parser.exit(2, error.json(include_input=False) + "\n")
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print(f"{data.slug} revision {version}")


if __name__ == "__main__":
    main()
