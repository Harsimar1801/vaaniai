import os
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config.settings import Settings
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(postgres_password="test"))) as client:
        yield client


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("postgres,redis", [(True, True), (False, True), (True, False), (False, False)])
def test_status_probes_independent(client, monkeypatch, postgres, redis):
    services = client.app.state.connections
    for name, up in (("postgres_ping", postgres), ("redis_ping", redis)):
        probe = AsyncMock(return_value=True) if up else AsyncMock(side_effect=ConnectionError("private-marker"))
        monkeypatch.setattr(services, name, probe)
    response = client.get("/api/v1/status")
    assert response.status_code == (200 if postgres and redis else 503)
    assert response.json() == {"backend": "connected",
                               "postgres": "connected" if postgres else "unavailable",
                               "redis": "connected" if redis else "unavailable"}
    assert response.headers["cache-control"] == "no-store"
    services.postgres_ping.assert_awaited_once()
    services.redis_ping.assert_awaited_once()


def test_origins(client):
    for origin, allowed in [("http://localhost:3000", True), ("https://elsewhere.example", False)]:
        response = client.get("/health", headers={"Origin": origin})
        assert response.headers.get("access-control-allow-origin") == (origin if allowed else None)


def test_invalid_port():
    with pytest.raises(ValidationError):
        Settings(postgres_password="test", postgres_port=65536)


@pytest.mark.skipif(os.getenv("RUN_CONNECTIVITY_TESTS") != "1", reason="requires running PostgreSQL and Redis")
def test_real_connections():
    with TestClient(create_app()) as live:
        response = live.get("/api/v1/status")
        assert response.status_code == 200
        assert response.json() == {"backend": "connected", "postgres": "connected", "redis": "connected"}
