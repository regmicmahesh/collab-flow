"""Health endpoint tests."""

import pytest


@pytest.mark.asyncio
async def test_root_health(client) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
