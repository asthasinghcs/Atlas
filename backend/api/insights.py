from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.dependencies import get_db
from reporting.overview import build_overview

router = APIRouter(prefix="/insights", tags=["Insights"])


@router.get("/")
def insights(db: Session = Depends(get_db)):
    return {"insights": build_overview(db)["insights"]}
