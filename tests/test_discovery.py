import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.models import DiscoveryRun, DiscoveryStatus, Job
from app.db.session import Base, get_db
from app.integrations.job_sources.base import Board, FetchResult
from app.main import app
from app.schemas.job import NormalizedJob
from app.services import discovery


@pytest.fixture
def database(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("set TEST_DATABASE_URL to run PostgreSQL integration tests")
    schema = "test_" + uuid.uuid4().hex
    admin = create_engine(url)
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(discovery, "SessionLocal", factory)
    def override():
        with factory() as session:
            yield session
    app.dependency_overrides[get_db] = override
    yield factory
    app.dependency_overrides.clear()
    engine.dispose()
    with admin.begin() as conn:
        conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
    admin.dispose()


def example_job(title="Engineer", board="example"):
    return NormalizedJob(external_id="123", source="greenhouse", source_board=board,
                         title=title, company="Example", description="Details",
                         apply_url="https://example.com/apply")


def test_postgres_upsert_and_paginated_endpoints(database):
    first = discovery.start_run()
    assert discovery.persist_run(first, [FetchResult([example_job()], 1, [])])["jobs_inserted"] == 1
    second = discovery.start_run()
    result = discovery.persist_run(second, [FetchResult([example_job("New title")], 1, [])])
    assert result["jobs_updated"] == 1 and result["jobs_inserted"] == 0
    third = discovery.start_run()
    discovery.persist_run(third, [FetchResult([example_job(board="other")], 1, [])])
    with TestClient(app) as client:
        page = client.get("/api/jobs?limit=1&offset=0").json()
        assert page["total"] == 2 and len(page["items"]) == 1
        item = client.get("/api/jobs/" + page["items"][0]["id"])
        assert item.status_code == 200
        assert client.get("/api/jobs/" + str(uuid.uuid4())).status_code == 404
        assert client.get("/api/jobs?limit=0").status_code == 422
    with database() as session:
        assert session.query(Job).filter_by(source_board="example").one().title == "New title"


def test_partial_failure_recorded(database):
    run_id = discovery.start_run()
    result = discovery.persist_run(run_id, [FetchResult([example_job()], 1, []),
                                             FetchResult([], 0, ["lever/example: HTTP 429"])])
    assert result["status"] == DiscoveryStatus.PARTIAL
    with database() as session:
        run = session.get(DiscoveryRun, run_id)
        assert run.completed_at is not None and "429" in run.error_message


def test_discovery_endpoint_orchestrates_partial_failure(database, monkeypatch):
    monkeypatch.setattr(discovery, "load_boards", lambda: [
        Board(source="greenhouse", board="example", company="Example"),
        Board(source="lever", board="example", company="Example"),
    ])

    async def fake_fetch(client, board):
        if board.source == "greenhouse":
            return FetchResult([example_job()], 1, [])
        return FetchResult([], 0, ["lever/example: HTTP 429"])

    monkeypatch.setattr(discovery, "fetch_board", fake_fetch)
    with TestClient(app) as client:
        result = client.post("/api/jobs/discover")
        assert result.status_code == 200
        assert result.json()["status"] == "partial"
        assert result.json()["jobs_inserted"] == 1
        assert client.get("/api/jobs").json()["total"] == 1
