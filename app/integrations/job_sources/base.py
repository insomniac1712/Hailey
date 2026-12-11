from dataclasses import dataclass
from typing import Protocol

import httpx
from pydantic import BaseModel, Field

from app.schemas.job import NormalizedJob


class Board(BaseModel):
    source: str = Field(pattern="^(greenhouse|lever)$")
    board: str = Field(pattern=r"^[A-Za-z0-9_-]+$")
    company: str = Field(min_length=1)
    region: str = Field(default="global", pattern="^(global|eu)$")


@dataclass
class FetchResult:
    jobs: list[NormalizedJob]
    fetched: int
    errors: list[str]


class JobSource(Protocol):
    async def fetch(self, client: httpx.AsyncClient, board: Board) -> FetchResult: ...
