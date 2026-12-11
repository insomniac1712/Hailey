import html

import httpx
from pydantic import ValidationError

from app.integrations.job_sources.base import Board, FetchResult
from app.schemas.job import NormalizedJob


class GreenhouseSource:
    async def fetch(self, client: httpx.AsyncClient, board: Board) -> FetchResult:
        response = await client.get(
            f"https://boards-api.greenhouse.io/v1/boards/{board.board}/jobs",
            params={"content": "true"},
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise TypeError("expected a jobs list")
        jobs, errors = [], []
        for index, item in enumerate(data["jobs"]):
            try:
                if not isinstance(item, dict) or item.get("id") is None:
                    raise ValueError("missing job object or id")
                location = item.get("location") or {}
                jobs.append(NormalizedJob(
                    external_id=str(item["id"]), source="greenhouse", source_board=board.board,
                    title=item.get("title"), company=board.company, location=location.get("name"),
                    description=html.unescape(item.get("content") or ""),
                    source_url=item.get("absolute_url"), apply_url=item.get("absolute_url"),
                    published_at=item.get("first_published"),
                ))
            except (ValueError, TypeError, AttributeError, ValidationError):
                errors.append(f"invalid listing at index {index}")
        return FetchResult(jobs, len(data["jobs"]), errors)
