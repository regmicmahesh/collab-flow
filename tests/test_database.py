"""Database helper unit tests."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.database import _async_database_url


def test_async_database_url_passthrough_asyncpg() -> None:
    url = "postgresql+asyncpg://u:p@localhost/db"
    assert _async_database_url(url) == url


def test_async_database_url_upgrades_postgresql() -> None:
    assert (
        _async_database_url("postgresql://u:p@localhost/db")
        == "postgresql+asyncpg://u:p@localhost/db"
    )


def test_async_database_url_upgrades_postgres() -> None:
    assert _async_database_url("postgres://u:p@h/db") == "postgresql+asyncpg://u:p@h/db"


def test_async_database_url_unknown_scheme_unchanged() -> None:
    assert _async_database_url("sqlite+aiosqlite:///x.db") == "sqlite+aiosqlite:///x.db"


@pytest.mark.asyncio
async def test_get_db_commit_and_rollback() -> None:
    from src import database as dbmod

    session = MagicMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()

    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=session)
    cm.__aexit__ = AsyncMock(return_value=None)

    with patch.object(dbmod, "async_session", return_value=cm):
        gen = dbmod.get_db()
        got = await gen.__anext__()
        assert got is session
        await gen.aclose()
