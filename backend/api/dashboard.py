from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.dependencies import get_db
from reporting.dashboard_builder import build_dashboard
from reporting.overview import build_overview

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/")
def dashboard(db: Session = Depends(get_db)):
    return build_dashboard(db=db, **build_overview(db))
