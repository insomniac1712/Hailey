from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Job
from app.db.session import get_db
from app.schemas.job import JobPage, JobRead
from app.services.discovery import discover

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("/discover")
async def discover_jobs() -> dict:
    return await discover()


@router.get("", response_model=JobPage)
def list_jobs(db: Annotated[Session, Depends(get_db)],
              limit: Annotated[int, Query(ge=1, le=100)] = 20,
              offset: Annotated[int, Query(ge=0)] = 0) -> JobPage:
    total = db.scalar(select(func.count()).select_from(Job))
    items = db.scalars(select(Job).order_by(Job.created_at.desc(), Job.id).offset(offset).limit(limit)).all()
    return JobPage(items=[JobRead.model_validate(item) for item in items], total=total, limit=limit, offset=offset)


@router.get("/{job_id}", response_model=JobRead)
def get_job(job_id: UUID, db: Annotated[Session, Depends(get_db)]) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
