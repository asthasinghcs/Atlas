from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.write_access import require_write_token
from db.dependencies import get_db
from ingestion.documents import lock_document_writes
from models.research import DependencyEvidence, EvidenceReview
from research.discovery import Discovery, discover
from research.read import list_cases, read_case
from schemas.research import EvidenceReviewInput, EvidenceReviewResult, ResearchResult, RevisionSummary, Slug

router = APIRouter(prefix="/research", tags=["Research"])
Database = Annotated[Session, Depends(get_db)]


@router.get("/", response_model=list[RevisionSummary])
def cases(db: Database):
    return list_cases(db)


@router.get("/discovery/", response_model=Discovery)
def discovery(db: Database):
    return discover(db)


@router.get("/evidence/{evidence_id}/reviews", response_model=list[EvidenceReviewResult])
def evidence_reviews(evidence_id: int, db: Database):
    if db.get(DependencyEvidence, evidence_id) is None:
        raise HTTPException(404, "Evidence passage not found")
    return list(db.scalars(
        select(EvidenceReview).where(EvidenceReview.evidence_id == evidence_id)
        .order_by(EvidenceReview.id.desc()).limit(100)
    ))


@router.post(
    "/evidence/{evidence_id}/reviews",
    response_model=EvidenceReviewResult,
    dependencies=[Depends(require_write_token)],
)
def write_evidence_review(evidence_id: int, data: EvidenceReviewInput, db: Database):
    with db.begin():
        lock_document_writes(db)
        if db.get(DependencyEvidence, evidence_id) is None:
            raise HTTPException(404, "Evidence passage not found")
        review = db.scalar(select(EvidenceReview).where(
            EvidenceReview.evidence_id == evidence_id,
            EvidenceReview.verdict == data.verdict,
            EvidenceReview.note == data.note,
        ).limit(1))
        if review is None:
            review = EvidenceReview(evidence_id=evidence_id, verdict=data.verdict, note=data.note)
            db.add(review)
            db.flush()
        return EvidenceReviewResult.model_validate(review)


@router.get("/{slug}", response_model=ResearchResult)
def investigation(
    slug: Slug, db: Database, version: Annotated[int | None, Query(ge=1)] = None
):
    result = read_case(db, slug, version)
    if result is None:
        raise HTTPException(404, "Investigation revision not found")
    return result
