"""Tests for input sanitization utilities."""

import pytest

from src.utils.sanitize import (
    strip_control_characters,
    strip_null_bytes,
    normalize_whitespace,
    truncate,
    normalize_unicode,
    sanitize_name,
    sanitize_description,
    MAX_NAME_LENGTH,
    MAX_DESCRIPTION_LENGTH,
)


class TestStripControlCharacters:
    """Tests for strip_control_characters."""

    def test_removes_null_byte(self):
        assert strip_control_characters("hello\x00world") == "helloworld"

    def test_removes_bell_and_backspace(self):
        assert strip_control_characters("a\x07b\x08c") == "abc"

    def test_preserves_tab_newline_cr(self):
        result = strip_control_characters("line1\n\tindented\r\n")
        assert result == "line1\n\tindented\r\n"

    def test_removes_c1_control_chars(self):
        assert strip_control_characters("test\x80\x9fvalue") == "testvalue"

    def test_empty_string(self):
        assert strip_control_characters("") == ""

    def test_normal_string_unchanged(self):
        s = "Hello, World! 123 @#$"
        assert strip_control_characters(s) == s


class TestStripNullBytes:
    """Tests for strip_null_bytes."""

    def test_removes_null_bytes(self):
        assert strip_null_bytes("a\x00b\x00c") == "abc"

    def test_no_null_bytes(self):
        assert strip_null_bytes("abc") == "abc"

    def test_only_null_bytes(self):
        assert strip_null_bytes("\x00\x00") == ""


class TestNormalizeWhitespace:
    """Tests for normalize_whitespace."""

    def test_collapses_spaces(self):
        assert normalize_whitespace("hello   world") == "hello world"

    def test_strips_leading_trailing(self):
        assert normalize_whitespace("  hello  ") == "hello"

    def test_tabs_and_newlines(self):
        assert normalize_whitespace("a\t\nb") == "a b"


class TestTruncate:
    """Tests for truncate."""

    def test_no_truncation_needed(self):
        assert truncate("short", 100) == "short"

    def test_truncates_at_word_boundary(self):
        result = truncate("hello world this is a test", 15)
        assert len(result) <= 15
        assert result == "hello world"

    def test_exact_length(self):
        s = "a" * 200
        assert truncate(s, 200) == s

    def test_long_single_word(self):
        s = "a" * 300
        result = truncate(s, 200)
        assert len(result) <= 200


class TestNormalizeUnicode:
    """Tests for normalize_unicode."""

    def test_nfc_normalization(self):
        # é as two codepoints (e + combining acute) → single codepoint
        decomposed = "e\u0301"
        result = normalize_unicode(decomposed)
        assert result == "é"
        assert len(result) == 1


class TestSanitizeName:
    """Tests for the full name sanitization pipeline."""

    def test_clean_input_unchanged(self):
        assert sanitize_name("My Workflow") == "My Workflow"

    def test_strips_null_bytes(self):
        assert sanitize_name("Work\x00flow") == "Workflow"

    def test_removes_control_chars(self):
        assert sanitize_name("Test\x07\x08Name") == "TestName"

    def test_collapses_whitespace(self):
        assert sanitize_name("  hello   world  ") == "hello world"

    def test_truncates_long_names(self):
        long_name = "a" * 500
        result = sanitize_name(long_name)
        assert len(result) <= MAX_NAME_LENGTH

    def test_unicode_normalization(self):
        result = sanitize_name("cafe\u0301")
        assert result == "café"


class TestSanitizeDescription:
    """Tests for the full description sanitization pipeline."""

    def test_preserves_newlines(self):
        result = sanitize_description("line1\nline2")
        assert "\n" in result

    def test_strips_null_bytes(self):
        assert "\\x00" not in sanitize_description("hello\x00world")

    def test_truncates_long_descriptions(self):
        long_desc = "word " * 2000
        result = sanitize_description(long_desc)
        assert len(result) <= MAX_DESCRIPTION_LENGTH

    def test_collapses_horizontal_whitespace_per_line(self):
        result = sanitize_description("  a   b  \n  c   d  ")
        assert result == "a b\nc d"
