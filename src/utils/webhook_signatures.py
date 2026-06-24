"""HMAC-SHA256 webhook signature verification.

Provides timing-safe signature comparison to prevent timing attacks
on webhook authentication. Each webhook config stores its own signing
secret, allowing per-integration key rotation.

Signature format: ``sha256=<hex-digest>``
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

import structlog

logger = structlog.get_logger()

SIGNATURE_PREFIX = "sha256="


def generate_signing_secret(nbytes: int = 32) -> str:
    """Generate a cryptographically secure signing secret.

    Args:
        nbytes: Number of random bytes (default 32 → 64 hex chars).

    Returns:
        A hex-encoded random secret suitable for HMAC-SHA256 signing.
    """
    return secrets.token_hex(nbytes)


def compute_signature(payload: bytes, secret: str) -> str:
    """Compute an HMAC-SHA256 signature for the given payload.

    Args:
        payload: Raw request body bytes.
        secret: The signing secret (hex-encoded or plain string).

    Returns:
        Signature string in ``sha256=<hex>`` format.
    """
    mac = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256)
    return f"{SIGNATURE_PREFIX}{mac.hexdigest()}"


def verify_signature(payload: bytes, secret: str, signature: str) -> bool:
    """Verify an incoming webhook signature using timing-safe comparison.

    The function strips the ``sha256=`` prefix before comparison and uses
    :func:`hmac.compare_digest` to prevent timing side-channel attacks.

    Args:
        payload: Raw request body bytes.
        secret: The signing secret associated with the webhook config.
        signature: The signature value from the ``X-CollabFlow-Signature``
            request header.

    Returns:
        ``True`` if the signature is valid, ``False`` otherwise.
    """
    if not signature.startswith(SIGNATURE_PREFIX):
        logger.warning("webhook_signature_missing_prefix", signature_start=signature[:10])
        return False

    expected = compute_signature(payload, secret)
    is_valid = hmac.compare_digest(expected, signature)

    if not is_valid:
        logger.warning("webhook_signature_mismatch")

    return is_valid
