"""Tests for webhook HMAC-SHA256 signature verification."""

from __future__ import annotations

import hashlib
import hmac

import pytest

from src.utils.webhook_signatures import (
    compute_signature,
    generate_signing_secret,
    verify_signature,
)


class TestGenerateSigningSecret:
    """Tests for secret generation."""

    def test_default_length(self) -> None:
        secret = generate_signing_secret()
        # 32 bytes → 64 hex characters
        assert len(secret) == 64

    def test_custom_length(self) -> None:
        secret = generate_signing_secret(nbytes=16)
        assert len(secret) == 32

    def test_uniqueness(self) -> None:
        secrets = {generate_signing_secret() for _ in range(50)}
        assert len(secrets) == 50, "Signing secrets must be unique"


class TestComputeSignature:
    """Tests for HMAC computation."""

    def test_deterministic(self) -> None:
        payload = b'{"event": "push"}'
        secret = "test-secret"
        sig1 = compute_signature(payload, secret)
        sig2 = compute_signature(payload, secret)
        assert sig1 == sig2

    def test_prefix(self) -> None:
        sig = compute_signature(b"data", "secret")
        assert sig.startswith("sha256=")

    def test_matches_stdlib(self) -> None:
        payload = b"hello world"
        secret = "my-secret"
        expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        assert compute_signature(payload, secret) == f"sha256={expected}"


class TestVerifySignature:
    """Tests for timing-safe signature verification."""

    def test_valid_signature(self) -> None:
        payload = b'{"action": "completed"}'
        secret = generate_signing_secret()
        signature = compute_signature(payload, secret)
        assert verify_signature(payload, secret, signature) is True

    def test_invalid_signature(self) -> None:
        payload = b'{"action": "completed"}'
        secret = generate_signing_secret()
        assert verify_signature(payload, secret, "sha256=deadbeef") is False

    def test_missing_prefix(self) -> None:
        payload = b"data"
        secret = "s"
        raw_hex = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        assert verify_signature(payload, secret, raw_hex) is False

    def test_tampered_payload(self) -> None:
        secret = generate_signing_secret()
        signature = compute_signature(b"original", secret)
        assert verify_signature(b"tampered", secret, signature) is False

    def test_wrong_secret(self) -> None:
        payload = b"data"
        signature = compute_signature(payload, "secret-a")
        assert verify_signature(payload, "secret-b", signature) is False

    def test_empty_payload(self) -> None:
        secret = generate_signing_secret()
        signature = compute_signature(b"", secret)
        assert verify_signature(b"", secret, signature) is True
