from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.base import Base
from models.document import Document
from models.entity import Entity


class ResearchCase(Base):
    __tablename__ = "research_cases"

    slug: Mapped[str] = mapped_column(String(80), primary_key=True)


class ResearchRevision(Base):
    __tablename__ = "research_revisions"
    __table_args__ = (
        UniqueConstraint("case_slug", "version", name="uq_research_revision_version"),
        UniqueConstraint("case_slug", "fingerprint", name="uq_research_revision_fingerprint"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    case_slug: Mapped[str] = mapped_column(ForeignKey("research_cases.slug"))
    version: Mapped[int]
    origin: Mapped[str] = mapped_column(String(12), server_default="analyst")
    fingerprint: Mapped[str] = mapped_column(String(64))
    as_of: Mapped[date] = mapped_column(Date)
    title: Mapped[str] = mapped_column(String(160))
    question: Mapped[str] = mapped_column(Text)
    hypothesis: Mapped[str] = mapped_column(Text)
    assumptions: Mapped[list[str]] = mapped_column(JSON)
    unknowns: Mapped[list[str]] = mapped_column(JSON)
    anchor_id: Mapped[int] = mapped_column(ForeignKey("entities.id"))
    anchor: Mapped[Entity] = relationship()
    dependencies: Mapped[list["Dependency"]] = relationship(order_by="Dependency.id")


class Dependency(Base):
    __tablename__ = "research_dependencies"
    __table_args__ = (
        UniqueConstraint("revision_id", "consumer_id", "supplier_id", "scope", name="uq_research_dependency"),
        CheckConstraint("consumer_id <> supplier_id", name="ck_research_dependency_distinct_entities"),
        CheckConstraint("state IN ('reported', 'planned')", name="ck_research_dependency_state"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    revision_id: Mapped[int] = mapped_column(ForeignKey("research_revisions.id"))
    consumer_id: Mapped[int] = mapped_column(ForeignKey("entities.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("entities.id"))
    scope: Mapped[str] = mapped_column(String(160))
    channel: Mapped[str] = mapped_column(String(80))
    state: Mapped[str] = mapped_column(String(12))
    consumer: Mapped[Entity] = relationship(foreign_keys=[consumer_id])
    supplier: Mapped[Entity] = relationship(foreign_keys=[supplier_id])
    evidence: Mapped[list["DependencyEvidence"]] = relationship(order_by="DependencyEvidence.id")


class DependencyEvidence(Base):
    __tablename__ = "research_evidence"
    __table_args__ = (
        UniqueConstraint("dependency_id", "document_id", "excerpt_start", "excerpt_end", name="uq_research_evidence_span"),
        CheckConstraint("excerpt_start >= 0 AND excerpt_end > excerpt_start", name="ck_research_evidence_span"),
        CheckConstraint("stance IN ('supports', 'qualifies', 'contradicts')", name="ck_research_evidence_stance"),
        Index("ix_research_evidence_document_id", "document_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dependency_id: Mapped[int] = mapped_column(ForeignKey("research_dependencies.id"))
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"))
    excerpt_start: Mapped[int] = mapped_column(Integer)
    excerpt_end: Mapped[int] = mapped_column(Integer)
    locator: Mapped[str] = mapped_column(String(160))
    stance: Mapped[str] = mapped_column(String(12))
    note: Mapped[str] = mapped_column(Text)
    document: Mapped[Document] = relationship()
    reviews: Mapped[list["EvidenceReview"]] = relationship(order_by="EvidenceReview.id")


class EvidenceReview(Base):
    __tablename__ = "research_evidence_reviews"
    __table_args__ = (
        CheckConstraint("verdict IN ('agree', 'question', 'challenge')", name="ck_evidence_review_verdict"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("research_evidence.id"), index=True)
    verdict: Mapped[str] = mapped_column(String(12))
    note: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
