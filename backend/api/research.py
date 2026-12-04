from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from db.dependencies import get_db
from research.read import list_cases, read_case
from schemas.research import ResearchResult, RevisionSummary, Slug

router = APIRouter(prefix="/research", tags=["Research"])
Database = Annotated[Session, Depends(get_db)]


@router.get("/", response_model=list[RevisionSummary])
def cases(db: Database):
    return list_cases(db)


@router.get("/{slug}", response_model=ResearchResult)
def investigation(
    slug: Slug, db: Database, version: Annotated[int | None, Query(ge=1)] = None
):
    result = read_case(db, slug, version)
    if result is None:
        raise HTTPException(404, "Investigation revision not found")
    return result
