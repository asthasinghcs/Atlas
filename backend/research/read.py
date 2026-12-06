from collections import defaultdict, deque
from datetime import timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from models.research import Dependency, DependencyEvidence, ResearchRevision
from schemas.research import DependencyResult, EvidenceResult, ExposurePath, ResearchResult, RevisionSummary

MAX_PATHS = 50


def list_cases(db: Session) -> list[RevisionSummary]:
    latest = (
        select(ResearchRevision.case_slug, func.max(ResearchRevision.version).label("version"))
        .group_by(ResearchRevision.case_slug).subquery()
    )
    revisions = db.scalars(
        select(ResearchRevision)
        .join(latest, (ResearchRevision.case_slug == latest.c.case_slug)
              & (ResearchRevision.version == latest.c.version))
        .order_by(ResearchRevision.as_of.desc(), ResearchRevision.case_slug)
        .limit(100)
    )
    return [summary(revision) for revision in revisions]


def summary(revision: ResearchRevision) -> RevisionSummary:
    return RevisionSummary(
        slug=revision.case_slug, title=revision.title, as_of=revision.as_of, version=revision.version,
        origin=revision.origin,
    )


def dependency_result(dependency: Dependency) -> DependencyResult:
    evidence = []
    for item in dependency.evidence:
        document = item.document
        evidence.append(EvidenceResult(
            id=item.id, document_id=document.id, title=document.title, publisher=document.source,
            source_type=document.source_type, url=document.url,
            published_at=document.published_at.replace(tzinfo=timezone.utc),
            locator=item.locator, stance=item.stance,
            excerpt=document.content[item.excerpt_start:item.excerpt_end], note=item.note,
            excerpt_start=item.excerpt_start, excerpt_end=item.excerpt_end,
        ))

    stances = {item.stance for item in evidence}
    if "contradicts" in stances:
        status = "contested"
    elif "supports" not in stances:
        status = "insufficient"
    elif "qualifies" in stances:
        status = "qualified"
    else:
        status = "source_reported"

    return DependencyResult(
        id=dependency.id, consumer=dependency.consumer.name, supplier=dependency.supplier.name,
        scope=dependency.scope, channel=dependency.channel, state=dependency.state, status=status, evidence=evidence,
        supporting_sources=len({item.document_id for item in evidence if item.stance == "supports"}),
    )


def exposure_paths(anchor_id: int, dependencies: list[Dependency], results: list[DependencyResult]):
    downstream = defaultdict(list)
    for dependency, result in zip(dependencies, results, strict=True):
        if result.status in {"source_reported", "qualified"}:
            downstream[dependency.supplier_id].append(dependency)

    paths = []
    queue = deque([(anchor_id, {anchor_id}, [], None)])
    while queue:
        supplier, visited, path, upstream_channel = queue.popleft()
        for dependency in downstream[supplier]:
            consumer = dependency.consumer_id
            if consumer in visited or (upstream_channel and dependency.channel != upstream_channel):
                continue
            if len(paths) == MAX_PATHS:
                return paths, True

            next_path = [*path, dependency.id]
            paths.append(ExposurePath(company=dependency.consumer.name, dependency_ids=next_path))
            if len(next_path) < 2:
                queue.append((consumer, visited | {consumer}, next_path, dependency.channel))

    return paths, False


def read_case(db: Session, slug: str, version: int | None) -> ResearchResult | None:
    versions = db.scalars(
        select(ResearchRevision).where(ResearchRevision.case_slug == slug)
        .order_by(ResearchRevision.version.desc())
    ).all()
    if not versions:
        return None

    chosen = versions[0].version if version is None else version
    revision = db.scalar(
        select(ResearchRevision)
        .where(ResearchRevision.case_slug == slug, ResearchRevision.version == chosen)
        .options(
            joinedload(ResearchRevision.anchor),
            selectinload(ResearchRevision.dependencies).options(
                joinedload(Dependency.consumer), joinedload(Dependency.supplier),
                selectinload(Dependency.evidence).joinedload(DependencyEvidence.document),
            ),
        )
    )
    if revision is None:
        return None

    results = [dependency_result(item) for item in revision.dependencies]
    paths, truncated = exposure_paths(revision.anchor_id, revision.dependencies, results)
    return ResearchResult(
        **summary(revision).model_dump(), anchor=revision.anchor.name, question=revision.question,
        hypothesis=revision.hypothesis, assumptions=revision.assumptions, unknowns=revision.unknowns,
        dependencies=results, paths=paths, paths_truncated=truncated,
        revisions=[summary(item) for item in versions],
    )
