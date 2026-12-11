import asyncio
import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import httpx
from pydantic import BaseModel, ValidationError, model_validator
from sqlalchemy import func, update
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.db.models import DiscoveryRun, DiscoveryStatus, Job
from app.db.session import SessionLocal
from app.integrations.job_sources.base import Board, FetchResult
from app.integrations.job_sources.greenhouse import GreenhouseSource
from app.integrations.job_sources.lever import LeverSource

logger = logging.getLogger(__name__)
SOURCES = {"greenhouse": GreenhouseSource(), "lever": LeverSource()}


class BoardConfig(BaseModel):
    boards: list[Board]

    @model_validator(mode="after")
    def unique_boards(self) -> "BoardConfig":
        keys = [(b.source, b.board) for b in self.boards]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate source and board")
        return self


def load_boards() -> list[Board]:
    with Path(get_settings().boards_file).open(encoding="utf-8") as file:
        return BoardConfig.model_validate(json.load(file)).boards


def start_run() -> UUID:
    with SessionLocal.begin() as session:
        run = DiscoveryRun(status=DiscoveryStatus.RUNNING)
        session.add(run)
        session.flush()
        return run.id


async def fetch_board(client: httpx.AsyncClient, board: Board) -> FetchResult:
    try:
        result = await SOURCES[board.source].fetch(client, board)
        result.errors = [f"{board.source}/{board.board}: {error}" for error in result.errors]
        return result
    except httpx.HTTPStatusError as exc:
        return FetchResult([], 0, [f"{board.source}/{board.board}: HTTP {exc.response.status_code}"])
    except httpx.TimeoutException:
        return FetchResult([], 0, [f"{board.source}/{board.board}: request timed out"])
    except (httpx.RequestError, ValueError, TypeError) as exc:
        return FetchResult([], 0, [f"{board.source}/{board.board}: invalid response or network error ({type(exc).__name__})"])


async def fetch_with_limit(client: httpx.AsyncClient, board: Board, semaphore: asyncio.Semaphore) -> FetchResult:
    async with semaphore:
        return await fetch_board(client, board)


def persist_run(run_id: UUID, results: list[FetchResult]) -> dict:
    errors = [error for result in results for error in result.errors]
    fetched = sum(result.fetched for result in results)
    jobs = {(j.source, j.source_board, j.external_id): j for r in results for j in r.jobs}
    inserted = updated = 0
    with SessionLocal.begin() as session:
        for job in jobs.values():
            values = job.model_dump(mode="json")
            values["published_at"] = job.published_at
            statement = insert(Job).values(**values).on_conflict_do_nothing(
                constraint="uq_job_source_board_external"
            ).returning(Job.id)
            if session.execute(statement).scalar_one_or_none() is not None:
                inserted += 1
            else:
                session.execute(
                    update(Job).where(
                        Job.source == job.source, Job.source_board == job.source_board,
                        Job.external_id == job.external_id,
                    ).values(**values, updated_at=func.now())
                )
                updated += 1
        successful_boards = sum(not r.errors or bool(r.jobs) for r in results)
        status = (DiscoveryStatus.COMPLETED if not errors else
                  DiscoveryStatus.PARTIAL if successful_boards else DiscoveryStatus.FAILED)
        run = session.get(DiscoveryRun, run_id)
        run.status = status
        run.jobs_fetched, run.jobs_inserted, run.jobs_updated = fetched, inserted, updated
        run.completed_at = datetime.now(UTC)
        run.error_message = "\n".join(errors) or None
        return {"id": run.id, "status": status, "jobs_fetched": fetched,
                "jobs_inserted": inserted, "jobs_updated": updated, "errors": errors}


def fail_run(run_id: UUID, message: str) -> None:
    with SessionLocal.begin() as session:
        session.execute(update(DiscoveryRun).where(DiscoveryRun.id == run_id).values(
            status=DiscoveryStatus.FAILED, completed_at=datetime.now(UTC), error_message=message,
        ))


async def discover() -> dict:
    run_id = await asyncio.to_thread(start_run)
    try:
        boards = await asyncio.to_thread(load_boards)
        if not boards:
            raise ValueError("no job boards configured")
        async with httpx.AsyncClient(timeout=httpx.Timeout(15.0), follow_redirects=False) as client:
            semaphore = asyncio.Semaphore(5)
            results = await asyncio.gather(*(fetch_with_limit(client, board, semaphore) for board in boards))
        return await asyncio.to_thread(persist_run, run_id, results)
    except (OSError, ValueError, ValidationError) as exc:
        message = f"Discovery configuration or response error: {type(exc).__name__}"
        logger.warning(message)
        await asyncio.to_thread(fail_run, run_id, message)
        return {"id": run_id, "status": DiscoveryStatus.FAILED, "jobs_fetched": 0,
                "jobs_inserted": 0, "jobs_updated": 0, "errors": [message]}
    except Exception:
        logger.exception("Discovery failed")
        await asyncio.to_thread(fail_run, run_id, "Internal discovery error")
        raise
