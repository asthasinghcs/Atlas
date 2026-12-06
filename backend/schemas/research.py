from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, model_validator

from schemas.document import DocumentCreate

Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=80)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Stance = Literal["supports", "qualifies", "contradicts"]
EvidenceStatus = Literal["source_reported", "qualified", "contested", "insufficient"]
DependencyState = Literal["reported", "planned"]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResearchSource(DocumentCreate):
    key: Slug
    url: HttpUrl
    published_at: datetime


class EvidenceInput(InputModel):
    source: Slug
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    locator: Label
    stance: Stance
    note: Note


class DependencyInput(InputModel):
    consumer: Label
    supplier: Label
    scope: Label
    channel: Slug
    state: DependencyState
    evidence: Annotated[list[EvidenceInput], Field(min_length=1, max_length=8)]


class ResearchImport(InputModel):
    slug: Slug
    title: Label
    as_of: date
    anchor: Label
    question: Note
    hypothesis: Note
    assumptions: Annotated[list[Note], Field(min_length=1, max_length=12)]
    unknowns: Annotated[list[Note], Field(min_length=1, max_length=12)]
    sources: Annotated[list[ResearchSource], Field(min_length=1, max_length=30)]
    dependencies: Annotated[list[DependencyInput], Field(min_length=1, max_length=60)]

    @model_validator(mode="after")
    def validate_references(self):
        sources = {source.key: source for source in self.sources}
        if len(sources) != len(self.sources) or len({source.url for source in self.sources}) != len(sources):
            raise ValueError("Source keys and URLs must each be unique")
        for source in self.sources:
            if source.published_at.date() > self.as_of:
                raise ValueError(f"Source {source.key} was published after the revision date")

        claims = set()
        used_sources = set()
        for dependency in self.dependencies:
            identity = (dependency.consumer, dependency.supplier, dependency.scope)
            if dependency.consumer == dependency.supplier or identity in claims:
                raise ValueError("Dependencies must be unique and connect two organizations")
            claims.add(identity)
            spans = set()
            for evidence in dependency.evidence:
                source = sources.get(evidence.source)
                if source is None or not 0 <= evidence.start < evidence.end <= len(source.content):
                    raise ValueError(f"Invalid evidence span for {evidence.source}")
                excerpt = source.content[evidence.start:evidence.end]
                span = (evidence.source, evidence.start, evidence.end)
                if not excerpt.strip() or len(excerpt) > 600 or span in spans:
                    raise ValueError("Evidence spans must be unique, nonempty, and at most 600 characters")
                spans.add(span)
                used_sources.add(evidence.source)

        if used_sources != set(sources):
            raise ValueError("Every imported source needs an evidence reference")
        return self


class RevisionSummary(BaseModel):
    slug: str
    title: str
    as_of: date
    version: int
    origin: Literal["analyst", "edgar"]


class EvidenceResult(BaseModel):
    id: int
    document_id: int
    title: str
    publisher: str
    source_type: str
    url: str
    published_at: datetime
    locator: str
    stance: Stance
    excerpt: str
    excerpt_start: int
    excerpt_end: int
    note: str


class EvidenceReviewInput(InputModel):
    verdict: Literal["agree", "question", "challenge"]
    note: Note


class EvidenceReviewResult(EvidenceReviewInput):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime


class DependencyResult(BaseModel):
    id: int
    consumer: str
    supplier: str
    scope: str
    channel: str
    state: DependencyState
    status: EvidenceStatus
    supporting_sources: int
    evidence: list[EvidenceResult]


class ExposurePath(BaseModel):
    company: str
    dependency_ids: list[int]


class ResearchResult(RevisionSummary):
    anchor: str
    question: str
    hypothesis: str
    assumptions: list[str]
    unknowns: list[str]
    dependencies: list[DependencyResult]
    paths: list[ExposurePath]
    paths_truncated: bool
    revisions: list[RevisionSummary]
