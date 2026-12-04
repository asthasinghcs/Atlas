from fastapi import (
    APIRouter,
    Depends
)

from sqlalchemy.orm import Session

from db.dependencies import get_db
from api.write_access import require_write_token

from reporting.snapshot_service import (
    capture_snapshot
)


router = APIRouter(
    prefix="/snapshot",
    tags=["Snapshots"]
)


@router.post("/", dependencies=[Depends(require_write_token)])
def create_snapshot(
    db: Session = Depends(get_db)
):

    capture_snapshot(db)

    return {
        "message":
            "Snapshot captured"
    }
