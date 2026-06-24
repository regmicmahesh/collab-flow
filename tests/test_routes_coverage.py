"""Exercise route handlers with dependency overrides (no live DB)."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.auth.security import get_current_user_id
from src.database import get_db
from src.main import app
from src.models.user import User
from src.routes import health as health_routes


class _ScalarResult:
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value

    def scalars(self):
        return self

    def all(self):
        return self._value if isinstance(self._value, list) else []


class _FakeSession:
    def __init__(self, execute_result=None):
        self._execute_result = execute_result
        self.added = []

    async def execute(self, _stmt):
        return _ScalarResult(self._execute_result)

    def add(self, obj):
        self.added.append(obj)
        if getattr(obj, "id", None) is None:
            obj.id = 99

    async def flush(self):
        return None

    async def delete(self, _obj):
        return None


async def _override_user():
    return 1


def _override_db(session: _FakeSession):
    async def _dep():
        yield session

    return _dep


@pytest.fixture
async def authed_client():
    session = _FakeSession(execute_result=None)
    app.dependency_overrides[get_current_user_id] = _override_user
    app.dependency_overrides[get_db] = _override_db(session)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, session
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_list_workflows_empty(authed_client):
    client, session = authed_client
    session._execute_result = []
    response = await client.get("/api/v1/workflows/")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_get_workflow_not_found(authed_client):
    client, _ = authed_client
    response = await client.get("/api/v1/workflows/1")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_workflow_not_found(authed_client):
    client, _ = authed_client
    response = await client.patch("/api/v1/workflows/9", json={"name": "x"})
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_workflow_not_found(authed_client):
    client, _ = authed_client
    response = await client.delete("/api/v1/workflows/9")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_trigger_execution_not_found(authed_client):
    client, _ = authed_client
    response = await client.post("/api/v1/executions/workflows/1/run")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_execution_history(authed_client):
    client, session = authed_client
    session._execute_result = []
    response = await client.get("/api/v1/executions/workflows/1/history")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_webhook_trigger_rejects_internal_url(authed_client):
    client, _ = authed_client
    response = await client.post(
        "/api/v1/triggers/webhook/1",
        params={"url": "https://127.0.0.1/admin"},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_webhook_trigger_accepts_public_url(authed_client):
    client, _ = authed_client
    with patch(
        "src.utils.url_validation._resolve_host_ips",
        return_value=[__import__("ipaddress").ip_address("1.1.1.1")],
    ):
        response = await client.post(
            "/api/v1/triggers/webhook/3",
            params={"url": "https://hooks.example.com/x"},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["workflow_id"] == 3
    assert body["url"] == "https://hooks.example.com/x"


@pytest.mark.asyncio
async def test_register_duplicate_email():
    existing = User(id=1, email="a@b.com", hashed_password="x", name="A")
    session = _FakeSession(execute_result=existing)
    app.dependency_overrides[get_db] = _override_db(session)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/register",
            json={"email": "a@b.com", "password": "password123", "name": "A"},
        )
    app.dependency_overrides.clear()
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_login_invalid_credentials():
    session = _FakeSession(execute_result=None)
    app.dependency_overrides[get_db] = _override_db(session)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/auth/login",
            params={"email": "nope@example.com", "password": "bad"},
        )
    app.dependency_overrides.clear()
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_health_router_handlers():
    body = await health_routes.health_check()
    assert body["status"] == "healthy"

    mock_conn = AsyncMock()
    mock_conn.__aenter__.return_value = mock_conn
    mock_conn.__aexit__.return_value = None
    mock_conn.execute = AsyncMock()

    with patch.object(health_routes, "engine") as engine:
        engine.connect.return_value = mock_conn
        ready = await health_routes.readiness_check()
    assert ready["status"] == "ready"

    with patch.object(health_routes, "engine") as engine:
        engine.connect.side_effect = RuntimeError("down")
        not_ready = await health_routes.readiness_check()
    assert not_ready["status"] == "not_ready"
