"""Input sanitization utilities for user-supplied text fields.

Provides consistent sanitization for workflow names, descriptions,
and other free-text inputs to prevent injection of control characters,
null bytes, and excessively long strings.
"""

from __future__ import annotations

import re
import unicodedata


# Matches C0/C1 control characters except common whitespace (tab, newline, CR)
_CONTROL_CHAR_RE = re.compile(
    r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]",
)

# Default maximum lengths per field type
MAX_NAME_LENGTH = 200
MAX_DESCRIPTION_LENGTH = 5000


def strip_control_characters(value: str) -> str:
    """Remove ASCII/Unicode control characters from a string.

    Preserves tabs, newlines, and carriage returns as they are valid
    whitespace in descriptions.  Null bytes are always removed.
    """
    return _CONTROL_CHAR_RE.sub("", value)


def strip_null_bytes(value: str) -> str:
    """Remove null bytes that can cause issues with C-based libraries and databases."""
    return value.replace("\x00", "")


def normalize_whitespace(value: str) -> str:
    """Collapse runs of whitespace into single spaces and strip leading/trailing."""
    return " ".join(value.split())


def truncate(value: str, max_length: int) -> str:
    """Truncate a string to *max_length* characters.

    If truncation occurs, the string is cut at the last word boundary
    before the limit to avoid splitting words.
    """
    if len(value) <= max_length:
        return value

    truncated = value[:max_length]
    # Try to break at the last space to avoid mid-word cuts
    last_space = truncated.rfind(" ")
    if last_space > max_length * 0.6:
        truncated = truncated[:last_space]
    return truncated.rstrip()


def normalize_unicode(value: str) -> str:
    """Normalize Unicode to NFC form for consistent storage and comparison."""
    return unicodedata.normalize("NFC", value)


def sanitize_name(value: str) -> str:
    """Full sanitization pipeline for short name fields (workflow name, step name).

    Pipeline order:
      1. Strip null bytes
      2. Remove control characters
      3. Normalize Unicode (NFC)
      4. Collapse whitespace
      5. Truncate to MAX_NAME_LENGTH
    """
    value = strip_null_bytes(value)
    value = strip_control_characters(value)
    value = normalize_unicode(value)
    value = normalize_whitespace(value)
    value = truncate(value, MAX_NAME_LENGTH)
    return value


def sanitize_description(value: str) -> str:
    """Full sanitization pipeline for longer text fields.

    Similar to :func:`sanitize_name` but preserves intentional newlines
    and uses a larger length limit.
    """
    value = strip_null_bytes(value)
    value = strip_control_characters(value)
    value = normalize_unicode(value)
    # Only collapse horizontal whitespace, keep newlines
    lines = value.splitlines()
    value = "\n".join(" ".join(line.split()) for line in lines)
    value = truncate(value, MAX_DESCRIPTION_LENGTH)
    return value
