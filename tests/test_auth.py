"""Auth route tests that do not require a live database."""

import pytest


@pytest.mark.asyncio
async def test_register_requires_body(client) -> None:
    """Missing body should fail validation without hitting business logic."""
    response = await client.post("/api/v1/auth/register", json={})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_login_requires_params(client) -> None:
    response = await client.post("/api/v1/auth/login")
    assert response.status_code == 422
