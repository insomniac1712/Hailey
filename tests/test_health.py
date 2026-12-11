from collections.abc import Iterator
from unittest.mock import Mock

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import app


def test_health() -> None:
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness() -> None:
    session = Mock(spec=Session)

    def override() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as client:
            response = client.get("/api/ready")
        assert response.status_code == 200
        assert response.json() == {"status": "ready"}
        session.execute.assert_called_once()
    finally:
        app.dependency_overrides.clear()


def test_readiness_when_database_unavailable() -> None:
    session = Mock(spec=Session)
    session.execute.side_effect = OperationalError("SELECT 1", {}, Exception("offline"))

    def override() -> Iterator[Session]:
        yield session

    app.dependency_overrides[get_db] = override
    try:
        with TestClient(app) as client:
            response = client.get("/api/ready")
        assert response.status_code == 503
        assert response.json() == {"detail": "Database unavailable"}
    finally:
        app.dependency_overrides.clear()
