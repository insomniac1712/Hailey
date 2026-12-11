from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class NormalizedJob(BaseModel):
    external_id: str = Field(min_length=1)
    source: str = Field(min_length=1)
    source_board: str = Field(min_length=1)
    title: str = Field(min_length=1)
    company: str = Field(min_length=1)
    location: str | None = None
    description: str = Field(min_length=1)
    employment_type: str | None = None
    source_url: HttpUrl | None = None
    apply_url: HttpUrl
    published_at: datetime | None = None

    @field_validator("external_id", "source", "source_board", "title", "company", "description")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value


class JobRead(NormalizedJob):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: datetime
    updated_at: datetime


class JobPage(BaseModel):
    items: list[JobRead]
    total: int
    limit: int
    offset: int
