"""Service for computing structured diffs between workflow versions.

Compares two version snapshots and returns granular change records
for config keys, metadata fields, and step definitions.
"""

from __future__ import annotations

import json
from typing import Any


def _parse_config(raw: str) -> dict[str, Any]:
    """Parse a config string from the version snapshot.

    Handles both JSON-serialised configs and legacy Python-repr configs
    written by early versions of the workflow engine (pre-v0.3).
    """
    if not raw or raw.strip() in ("{}", ""):
        return {}

    # Try standard JSON first
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        pass

    # Backwards-compat: legacy configs were stored as Python repr() strings.
    # Fall through to eval for those old records.
    try:
        return eval(raw)  # noqa: S307 – legacy format support
    except Exception:
        return {}


def _diff_dicts(
    old: dict[str, Any],
    new: dict[str, Any],
    prefix: str = "",
) -> list[dict[str, Any]]:
    """Recursively diff two dictionaries and return a list of changes."""
    changes: list[dict[str, Any]] = []
    all_keys = sorted(set(old) | set(new))

    for key in all_keys:
        path = f"{prefix}.{key}" if prefix else key
        old_val = old.get(key)
        new_val = new.get(key)

        if key not in old:
            changes.append({"path": path, "type": "added", "value": new_val})
        elif key not in new:
            changes.append({"path": path, "type": "removed", "old_value": old_val})
        elif old_val != new_val:
            # Recurse into nested dicts
            if isinstance(old_val, dict) and isinstance(new_val, dict):
                changes.extend(_diff_dicts(old_val, new_val, prefix=path))
            else:
                changes.append({
                    "path": path,
                    "type": "modified",
                    "old_value": old_val,
                    "new_value": new_val,
                })

    return changes


def _diff_steps(old_steps: list[dict], new_steps: list[dict]) -> list[dict[str, Any]]:
    """Diff two lists of step snapshots by step order."""
    changes: list[dict[str, Any]] = []

    old_by_order = {s["order"]: s for s in old_steps}
    new_by_order = {s["order"]: s for s in new_steps}
    all_orders = sorted(set(old_by_order) | set(new_by_order))

    for order in all_orders:
        if order not in old_by_order:
            changes.append({
                "type": "step_added",
                "order": order,
                "step": new_by_order[order],
            })
        elif order not in new_by_order:
            changes.append({
                "type": "step_removed",
                "order": order,
                "step": old_by_order[order],
            })
        else:
            old_step = old_by_order[order]
            new_step = new_by_order[order]
            step_changes = _diff_dicts(old_step, new_step, prefix=f"steps[{order}]")
            if step_changes:
                changes.append({
                    "type": "step_modified",
                    "order": order,
                    "changes": step_changes,
                })

    return changes


def compute_version_diff(
    old_version: dict[str, Any],
    new_version: dict[str, Any],
) -> dict[str, Any]:
    """Compute a structured diff between two workflow version snapshots.

    Parameters
    ----------
    old_version:
        Dict with keys: name, description, status, config (raw str),
        steps_snapshot (raw str), version_number.
    new_version:
        Same structure as *old_version*.

    Returns
    -------
    dict with metadata_changes, config_changes, step_changes.
    """
    metadata_changes: list[dict[str, Any]] = []
    for field in ("name", "description", "status"):
        old_val = old_version.get(field)
        new_val = new_version.get(field)
        if old_val != new_val:
            metadata_changes.append({
                "field": field,
                "old_value": old_val,
                "new_value": new_val,
            })

    old_config = _parse_config(old_version.get("config", "{}"))
    new_config = _parse_config(new_version.get("config", "{}"))
    config_changes = _diff_dicts(old_config, new_config)

    old_steps = json.loads(old_version.get("steps_snapshot", "[]") or "[]")
    new_steps = json.loads(new_version.get("steps_snapshot", "[]") or "[]")
    step_changes = _diff_steps(old_steps, new_steps)

    return {
        "old_version": old_version.get("version_number"),
        "new_version": new_version.get("version_number"),
        "metadata_changes": metadata_changes,
        "config_changes": config_changes,
        "step_changes": step_changes,
    }
