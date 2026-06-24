"""Tests for admin dashboard endpoints (CF-390)."""

from __future__ import annotations

import pytest

from src.routes.admin import _CurrentUser, _get_admin_user


class TestCurrentUserModel:
    """Unit tests for the lightweight _CurrentUser wrapper."""

    def test_default_role_is_member(self) -> None:
        user = _CurrentUser(id=1)
        assert user.role == "member"

    def test_custom_role(self) -> None:
        user = _CurrentUser(id=1, role="admin")
        assert user.role == "admin"


class TestGetAdminUser:
    """Tests for the admin privilege check dependency."""

    @pytest.mark.asyncio
    async def test_rejects_non_admin_user(self) -> None:
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            await _get_admin_user(user_id=1, x_admin_override=None)
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_admin_override_grants_access(self) -> None:
        """Admin override header should grant admin access for testing."""
        user = await _get_admin_user(user_id=1, x_admin_override="true")
        assert user.role == "admin"
        assert user.id == 1


class TestAdminEndpointsAuth:
    """Integration tests verifying authentication is required."""

    @pytest.mark.asyncio
    async def test_list_users_requires_auth(self, client) -> None:
        response = await client.get("/api/v1/admin/users")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_user_stats_requires_auth(self, client) -> None:
        response = await client.get("/api/v1/admin/users/stats")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_deactivate_requires_auth(self, client) -> None:
        response = await client.post("/api/v1/admin/users/1/deactivate")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_promote_requires_auth(self, client) -> None:
        response = await client.post("/api/v1/admin/users/1/promote")
        assert response.status_code == 401
