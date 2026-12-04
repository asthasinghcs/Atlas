from datetime import datetime, timezone
from typing import Annotated

from pydantic import BaseModel, ConfigDict, HttpUrl, StringConstraints, field_validator


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100_000)]
    source: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    source_type: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    url: HttpUrl | None = None
    published_at: datetime | None = None

    @field_validator("url")
    @classmethod
    def reject_url_credentials(cls, value):
        if value is not None and (value.username is not None or value.password is not None):
            raise ValueError("Source URLs cannot contain credentials")
        return value

    @field_validator("published_at")
    @classmethod
    def publication_time_in_utc(cls, value):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Publication time must include its UTC offset")
        return value.astimezone(timezone.utc)
