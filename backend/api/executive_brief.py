from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from db.dependencies import get_db
from reporting.overview import build_overview

router = APIRouter(prefix="/executive-brief", tags=["Executive Brief"])


@router.get("/")
def executive_brief(db: Session = Depends(get_db)):
    return {"brief": build_overview(db)["executive_brief"]}
