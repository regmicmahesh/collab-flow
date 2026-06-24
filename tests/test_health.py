import pytest


@pytest.mark.asyncio
async def test_health_check(client):
    """Health endpoint should return 200 with status."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data


@pytest.mark.asyncio
async def test_detailed_health(client):
    """Detailed health endpoint should return system info."""
    response = await client.get("/health/details")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "python_version" in data
    assert "uptime_seconds" in data
    assert "memory" in data
    assert "rss_mb" in data["memory"]
    assert "dependencies" in data
    assert "fastapi" in data["dependencies"]


@pytest.mark.asyncio
async def test_detailed_health_includes_environment(client):
    """Detailed health should include environment info."""
    response = await client.get("/health/details")
    data = response.json()
    assert "environment" in data
    assert "auth" in data
    assert "algorithm" in data["auth"]
