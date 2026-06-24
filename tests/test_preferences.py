"""Tests for user preferences endpoints."""

from __future__ import annotations

import pytest


class TestPreferenceSchemas:
    """Validate preference schema constraints."""

    def test_preference_key_max_length(self) -> None:
        from src.schemas.preference import PreferenceCreate

        # Should accept valid key
        pref = PreferenceCreate(key="theme", value="dark")
        assert pref.key == "theme"

    def test_preference_key_empty_rejected(self) -> None:
        from src.schemas.preference import PreferenceCreate

        with pytest.raises(Exception):
            PreferenceCreate(key="", value="dark")

    def test_preference_key_too_long_rejected(self) -> None:
        from src.schemas.preference import PreferenceCreate

        with pytest.raises(Exception):
            PreferenceCreate(key="x" * 101, value="dark")

    def test_bulk_update_max_items(self) -> None:
        from src.schemas.preference import PreferenceBulkUpdate, PreferenceCreate

        items = [PreferenceCreate(key=f"k{i}", value=i) for i in range(50)]
        bulk = PreferenceBulkUpdate(preferences=items)
        assert len(bulk.preferences) == 50

    def test_bulk_update_exceeds_max_rejected(self) -> None:
        from src.schemas.preference import PreferenceBulkUpdate, PreferenceCreate

        items = [PreferenceCreate(key=f"k{i}", value=i) for i in range(51)]
        with pytest.raises(Exception):
            PreferenceBulkUpdate(preferences=items)

    def test_value_accepts_nested_json(self) -> None:
        from src.schemas.preference import PreferenceCreate

        pref = PreferenceCreate(
            key="notifications",
            value={"email": True, "sms": False, "channels": ["general"]},
        )
        assert pref.value["email"] is True

    def test_value_accepts_primitives(self) -> None:
        from src.schemas.preference import PreferenceCreate

        for val in [42, "hello", True, None, [1, 2, 3]]:
            pref = PreferenceCreate(key="test", value=val)
            assert pref.value == val
