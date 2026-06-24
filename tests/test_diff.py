"""Tests for workflow version diff functionality."""

import pytest

from src.services.workflow_diff import compute_version_diff, _parse_config, _diff_dicts


class TestParseConfig:
    """Tests for config string parsing."""

    def test_valid_json(self):
        result = _parse_config('{"key": "value"}')
        assert result == {"key": "value"}

    def test_empty_string(self):
        assert _parse_config("") == {}

    def test_empty_braces(self):
        assert _parse_config("{}") == {}

    def test_none_input(self):
        assert _parse_config(None) == {}

    def test_nested_json(self):
        result = _parse_config('{"a": {"b": 1}}')
        assert result == {"a": {"b": 1}}


class TestDiffDicts:
    """Tests for recursive dict diffing."""

    def test_identical_dicts(self):
        assert _diff_dicts({"a": 1}, {"a": 1}) == []

    def test_added_key(self):
        changes = _diff_dicts({}, {"key": "value"})
        assert len(changes) == 1
        assert changes[0]["type"] == "added"
        assert changes[0]["path"] == "key"

    def test_removed_key(self):
        changes = _diff_dicts({"key": "value"}, {})
        assert len(changes) == 1
        assert changes[0]["type"] == "removed"

    def test_modified_value(self):
        changes = _diff_dicts({"key": "old"}, {"key": "new"})
        assert len(changes) == 1
        assert changes[0]["type"] == "modified"
        assert changes[0]["old_value"] == "old"
        assert changes[0]["new_value"] == "new"

    def test_nested_diff(self):
        old = {"outer": {"inner": 1}}
        new = {"outer": {"inner": 2}}
        changes = _diff_dicts(old, new)
        assert len(changes) == 1
        assert changes[0]["path"] == "outer.inner"


class TestComputeVersionDiff:
    """Tests for the full diff computation."""

    def test_no_changes(self):
        v = {
            "version_number": 1,
            "name": "test",
            "description": "desc",
            "status": "draft",
            "config": "{}",
            "steps_snapshot": "[]",
        }
        diff = compute_version_diff(v, v)
        assert diff["metadata_changes"] == []
        assert diff["config_changes"] == []
        assert diff["step_changes"] == []

    def test_name_change(self):
        old = {
            "version_number": 1, "name": "old", "description": "",
            "status": "draft", "config": "{}", "steps_snapshot": "[]",
        }
        new = {
            "version_number": 2, "name": "new", "description": "",
            "status": "draft", "config": "{}", "steps_snapshot": "[]",
        }
        diff = compute_version_diff(old, new)
        assert len(diff["metadata_changes"]) == 1
        assert diff["metadata_changes"][0]["field"] == "name"

    def test_config_change(self):
        old = {
            "version_number": 1, "name": "test", "description": "",
            "status": "draft", "config": '{"timeout": 30}', "steps_snapshot": "[]",
        }
        new = {
            "version_number": 2, "name": "test", "description": "",
            "status": "draft", "config": '{"timeout": 60}', "steps_snapshot": "[]",
        }
        diff = compute_version_diff(old, new)
        assert len(diff["config_changes"]) == 1
        assert diff["config_changes"][0]["path"] == "timeout"

    def test_step_added(self):
        old = {
            "version_number": 1, "name": "test", "description": "",
            "status": "draft", "config": "{}", "steps_snapshot": "[]",
        }
        new = {
            "version_number": 2, "name": "test", "description": "",
            "status": "draft", "config": "{}",
            "steps_snapshot": '[{"order": 1, "name": "step1", "step_type": "http"}]',
        }
        diff = compute_version_diff(old, new)
        assert len(diff["step_changes"]) == 1
        assert diff["step_changes"][0]["type"] == "step_added"


@pytest.mark.asyncio
async def test_diff_requires_auth(client):
    """Should return 401 when diffing without authentication."""
    response = await client.get("/api/v1/workflows/1/diff?old=1&new=2")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_diff_same_version_rejected(client):
    """Should return 400 when diffing same version against itself."""
    # Would need valid auth - placeholder
    pass
