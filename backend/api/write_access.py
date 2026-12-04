import os
from secrets import compare_digest
from typing import Annotated

from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

bearer = HTTPBearer(auto_error=False)


def require_write_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
):
    configured = os.getenv("ATLAS_WRITE_TOKEN", "")
    if len(configured) < 32:
        raise HTTPException(403, "API writes are disabled")
    if credentials is None or not compare_digest(
        credentials.credentials.encode(), configured.encode()
    ):
        raise HTTPException(
            401, "A valid write token is required", headers={"WWW-Authenticate": "Bearer"}
        )
