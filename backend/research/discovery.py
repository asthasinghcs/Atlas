from collections import defaultdict
from datetime import date
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from models.research import Dependency, DependencyEvidence, EvidenceReview, ResearchRevision
from research.read import dependency_result
from schemas.research import DependencyResult


class Finding(BaseModel):
    case_slug: str
    revision: int
    as_of: date
    dependency: DependencyResult


class Signal(BaseModel):
    kind: Literal["conflict", "challenge", "shared_supplier", "change", "qualification"]
    title: str
    uncertainty: str
    findings: list[Finding]


class Discovery(BaseModel):
    signals: list[Signal]
    cases: int
    truncated: bool


def _signature(dependency: DependencyResult):
    return dependency.state, dependency.status, frozenset(
        (item.url, item.stance, item.excerpt) for item in dependency.evidence
    )


def discover(db: Session) -> Discovery:
    latest = (
        select(ResearchRevision.case_slug, func.max(ResearchRevision.version).label("version"))
        .group_by(ResearchRevision.case_slug).order_by(ResearchRevision.case_slug).limit(51).subquery()
    )
    revisions = db.scalars(
        select(ResearchRevision).join(latest, ResearchRevision.case_slug == latest.c.case_slug)
        .where(ResearchRevision.version.in_((latest.c.version, latest.c.version - 1)))
        .order_by(ResearchRevision.case_slug, ResearchRevision.version.desc())
        .options(selectinload(ResearchRevision.dependencies).options(
            joinedload(Dependency.consumer), joinedload(Dependency.supplier),
            selectinload(Dependency.evidence).joinedload(DependencyEvidence.document),
        ))
    ).all()
    cases = defaultdict(list)
    for revision in revisions:
        cases[revision.case_slug].append(revision)
    truncated = len(cases) > 50
    cases = dict(list(cases.items())[:50])
    current_findings = []
    signals = []
    supplier_groups = defaultdict(list)
    for slug, revisions in cases.items():
        current = revisions[0]
        previous = revisions[1] if len(revisions) > 1 else None
        prior = {
            (item.consumer.name, item.supplier.name, item.channel, item.scope): dependency_result(item)
            for item in previous.dependencies
        } if previous else {}
        current_keys = set()
        for item in current.dependencies:
            dependency = dependency_result(item)
            label = f"{dependency.consumer} → {dependency.supplier}"
            finding = Finding(case_slug=slug, revision=current.version, as_of=current.as_of, dependency=dependency)
            current_findings.append(finding)
            if dependency.status in {"contested", "qualified"}:
                conflict = dependency.status == "contested"
                signals.append(Signal(
                    kind="conflict" if conflict else "qualification", title=label,
                    uncertainty=(
                        "A cited source contradicts the claim. Resolve the disagreement before using this exposure."
                        if conflict else "A source limits how broadly this dependency can be interpreted."
                    ),
                    findings=[finding],
                ))
            if dependency.status in {"source_reported", "qualified"} and dependency.state == "reported":
                supplier_groups[dependency.supplier, dependency.channel].append(finding)
            identity = (dependency.consumer, dependency.supplier, dependency.channel, dependency.scope)
            current_keys.add(identity)
            earlier = prior.get(identity)
            if earlier and _signature(earlier) != _signature(dependency):
                signals.append(Signal(
                    kind="change", title=label,
                    uncertainty="The evidence changed between saved revisions. This alone does not establish a change in operations.",
                    findings=[
                        Finding(case_slug=slug, revision=previous.version, as_of=previous.as_of, dependency=earlier),
                        finding,
                    ],
                ))
            elif previous and current.as_of > previous.as_of and earlier is None:
                signals.append(Signal(
                    kind="change", title=f"{label} · newly recorded",
                    uncertainty="The claim appears in the later dated revision. Its start date and any change in volumes are unknown.",
                    findings=[finding],
                ))
        if previous and current.as_of > previous.as_of:
            for identity, removed in prior.items():
                if identity not in current_keys:
                    signals.append(Signal(
                        kind="change", title=f"{removed.consumer} → {removed.supplier} · absent from latest revision",
                        uncertainty="Atlas found this claim in the earlier revision. Its absence alone does not establish that the relationship ended.",
                        findings=[Finding(
                            case_slug=slug, revision=previous.version, as_of=previous.as_of, dependency=removed,
                        )],
                    ))
    evidence_ids = {item.id for finding in current_findings for item in finding.dependency.evidence}
    challenged_ids = set(db.scalars(
        select(EvidenceReview.evidence_id).where(
            EvidenceReview.evidence_id.in_(evidence_ids), EvidenceReview.verdict == "challenge",
        ).distinct()
    ))
    for finding in current_findings:
        if any(item.id in challenged_ids for item in finding.dependency.evidence):
            signals.append(Signal(
                kind="challenge", title=f"{finding.dependency.consumer} → {finding.dependency.supplier}",
                uncertainty="An analyst challenged a passage. The review has not changed the published finding.",
                findings=[finding],
            ))
    for (supplier, _channel), findings in supplier_groups.items():
        consumers = {finding.dependency.consumer for finding in findings}
        supporting_publishers = {
            item.publisher for finding in findings for item in finding.dependency.evidence if item.stance == "supports"
        }
        if len(consumers) >= 2 and len(supporting_publishers) >= 2:
            signals.append(Signal(
                kind="shared_supplier", title=f"{supplier} · {len(consumers)} disclosed customers",
                uncertainty="Sources point to a shared supplier in one product channel. Volumes, substitution, and disruption likelihood are unverified.",
                findings=findings,
            ))
    priority = {"conflict": 0, "challenge": 1, "shared_supplier": 2, "change": 3, "qualification": 4}
    signals.sort(key=lambda signal: (priority[signal.kind], signal.title.casefold()))
    return Discovery(signals=signals[:60], cases=len(cases), truncated=truncated or len(signals) > 60)
