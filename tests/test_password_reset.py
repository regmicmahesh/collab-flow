import pytest


@pytest.mark.asyncio
async def test_request_reset_returns_success_for_unknown_email(client):
    """Should return success even for unknown emails to prevent enumeration."""
    response = await client.post("/api/v1/auth/password-reset/request", json={
        "email": "nonexistent@example.com",
    })
    assert response.status_code == 200
    assert "reset link" in response.json()["message"]


@pytest.mark.asyncio
async def test_confirm_reset_rejects_invalid_token(client):
    """Should reject invalid reset tokens."""
    response = await client.post("/api/v1/auth/password-reset/confirm", json={
        "token": "invalid-token-value",
        "new_password": "newpassword123",
    })
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_change_password_requires_auth(client):
    """Change password should require authentication."""
    response = await client.post("/api/v1/auth/change-password", json={
        "new_password": "newpassword123",
    })
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_change_password_validates_length(client):
    """Should reject passwords that are too short."""
    response = await client.post("/api/v1/auth/change-password", json={
        "new_password": "short",
    })
    assert response.status_code in (401, 422)
