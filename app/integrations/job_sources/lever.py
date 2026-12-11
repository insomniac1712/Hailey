import httpx
from pydantic import ValidationError

from app.integrations.job_sources.base import Board, FetchResult
from app.schemas.job import NormalizedJob


class LeverSource:
    async def fetch(self, client: httpx.AsyncClient, board: Board) -> FetchResult:
        host = "api.eu.lever.co" if board.region == "eu" else "api.lever.co"
        response = await client.get(f"https://{host}/v0/postings/{board.board}", params={"mode": "json"})
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, list):
            raise TypeError("expected a postings list")
        jobs, errors = [], []
        for index, item in enumerate(data):
            try:
                if not isinstance(item, dict) or not item.get("id"):
                    raise ValueError("missing job object or id")
                categories = item.get("categories") or {}
                parts = [item.get("descriptionPlain") or item.get("description") or ""]
                for section in item.get("lists") or []:
                    parts.extend([section.get("text") or "", section.get("content") or ""])
                parts.append(item.get("additionalPlain") or item.get("additional") or "")
                jobs.append(NormalizedJob(
                    external_id=item["id"], source="lever", source_board=board.board,
                    title=item.get("text"), company=board.company,
                    location=categories.get("location"), employment_type=categories.get("commitment"),
                    description="\n".join(part for part in parts if part),
                    source_url=item.get("hostedUrl"), apply_url=item.get("applyUrl"),
                ))
            except (ValueError, TypeError, AttributeError, ValidationError):
                errors.append(f"invalid listing at index {index}")
        return FetchResult(jobs, len(data), errors)
