"""Auth security unit tests."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from src.auth.security import (
    create_access_token,
    get_current_user_id,
    hash_password,
    verify_password,
)


def test_hash_and_verify_password() -> None:
    with (
        patch("src.auth.security.pwd_context.hash", return_value="hashed-value"),
        patch("src.auth.security.pwd_context.verify", side_effect=[True, False]),
    ):
        assert hash_password("secret-pass") == "hashed-value"
        assert verify_password("secret-pass", "hashed-value") is True
        assert verify_password("wrong", "hashed-value") is False


def test_create_access_token_returns_string() -> None:
    with patch("src.auth.security.jwt.encode", return_value="tok.en.value") as encode:
        token = create_access_token({"sub": "42"})
    assert token == "tok.en.value"
    encode.assert_called_once()


def test_create_access_token_custom_expiry() -> None:
    with patch("src.auth.security.jwt.encode", return_value="tok") as encode:
        create_access_token({"sub": "1"}, expires_delta=timedelta(minutes=1))
    assert encode.called


@pytest.mark.asyncio
async def test_get_current_user_id_invalid_token() -> None:
    with pytest.raises(HTTPException) as exc:
        await get_current_user_id("not-a-valid-jwt")
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user_id_valid_token() -> None:
    with patch("src.auth.security.jwt.decode", return_value={"sub": "7"}):
        user_id = await get_current_user_id("any-token")
    assert user_id == 7


@pytest.mark.asyncio
async def test_get_current_user_id_missing_sub() -> None:
    with (
        patch("src.auth.security.jwt.decode", return_value={"role": "admin"}),
        pytest.raises(HTTPException) as exc,
    ):
        await get_current_user_id("any-token")
    assert exc.value.status_code == 401
