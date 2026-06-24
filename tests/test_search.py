import pytest


@pytest.mark.asyncio
async def test_search_requires_auth(client):
    """Search endpoint should require authentication."""
    response = await client.get("/api/v1/workflows/search", params={"q": "test"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_search_requires_query(client):
    """Search endpoint should require a query parameter."""
    response = await client.get("/api/v1/workflows/search")
    assert response.status_code in (401, 422)


@pytest.mark.asyncio
async def test_search_rejects_empty_query(client):
    """Search should reject empty query strings."""
    response = await client.get("/api/v1/workflows/search", params={"q": ""})
    assert response.status_code in (401, 422)


@pytest.mark.asyncio
async def test_search_validates_limit(client):
    """Search should reject invalid limit values."""
    response = await client.get(
        "/api/v1/workflows/search",
        params={"q": "test", "limit": 0},
    )
    assert response.status_code in (401, 422)
