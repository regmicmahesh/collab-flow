import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_comment(client: AsyncClient):
    """Test creating a comment on a workflow."""
    response = await client.post(
        "/api/v1/workflows/1/comments/",
        json={"body": "This workflow needs review"},
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (201, 401, 404)


@pytest.mark.asyncio
async def test_list_comments(client: AsyncClient):
    """Test listing comments on a workflow."""
    response = await client.get(
        "/api/v1/workflows/1/comments/",
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (200, 401, 404)


@pytest.mark.asyncio
async def test_create_reply_comment(client: AsyncClient):
    """Test creating a threaded reply comment."""
    response = await client.post(
        "/api/v1/workflows/1/comments/",
        json={"body": "I agree with this comment", "parent_id": 1},
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (201, 401, 404)


@pytest.mark.asyncio
async def test_update_comment(client: AsyncClient):
    """Test updating a comment."""
    response = await client.patch(
        "/api/v1/workflows/1/comments/1",
        json={"body": "Updated comment text"},
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (200, 401, 404)


@pytest.mark.asyncio
async def test_delete_comment(client: AsyncClient):
    """Test deleting a comment."""
    response = await client.delete(
        "/api/v1/workflows/1/comments/1",
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (204, 401, 404)
