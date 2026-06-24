"""Unit tests for webhook URL SSRF validation (CF-291)."""

import ipaddress
from unittest.mock import patch

import pytest

from src.utils.url_validation import UnsafeWebhookURLError, validate_webhook_url


def test_rejects_empty_url() -> None:
    with pytest.raises(UnsafeWebhookURLError, match="required"):
        validate_webhook_url("")


def test_rejects_http_scheme() -> None:
    with pytest.raises(UnsafeWebhookURLError, match="HTTPS"):
        validate_webhook_url("http://example.com/hook")


def test_rejects_non_http_schemes() -> None:
    for url in ("file:///etc/passwd", "gopher://evil", "ftp://example.com"):
        with pytest.raises(UnsafeWebhookURLError, match="HTTPS"):
            validate_webhook_url(url)


def test_rejects_missing_hostname() -> None:
    with pytest.raises(UnsafeWebhookURLError, match="hostname"):
        validate_webhook_url("https:///path-only")


def test_rejects_credentials_in_url() -> None:
    with pytest.raises(UnsafeWebhookURLError, match="credentials"):
        validate_webhook_url("https://user:pass@example.com/hook")


def test_rejects_localhost_hostname() -> None:
    with pytest.raises(UnsafeWebhookURLError, match="not allowed"):
        validate_webhook_url("https://localhost/hook")


def test_rejects_loopback_ip_literal() -> None:
    with pytest.raises(UnsafeWebhookURLError, match="private or internal"):
        validate_webhook_url("https://127.0.0.1/hook")


def test_rejects_private_ip_literals() -> None:
    for ip in ("10.0.0.1", "192.168.1.1", "172.16.0.5", "169.254.169.254"):
        with pytest.raises(UnsafeWebhookURLError, match="private or internal"):
            validate_webhook_url(f"https://{ip}/hook")


def test_rejects_ipv6_loopback() -> None:
    with pytest.raises(UnsafeWebhookURLError, match="private or internal"):
        validate_webhook_url("https://[::1]/hook")


def test_accepts_public_https_url() -> None:
    public_ip = ipaddress.ip_address("93.184.216.34")  # example.com

    with patch("src.utils.url_validation._resolve_host_ips", return_value=[public_ip]):
        result = validate_webhook_url("https://example.com/webhooks/cf")

    assert result == "https://example.com/webhooks/cf"


def test_rejects_hostname_resolving_to_private_ip() -> None:
    private_ip = ipaddress.ip_address("10.0.0.50")

    with (
        patch("src.utils.url_validation._resolve_host_ips", return_value=[private_ip]),
        pytest.raises(UnsafeWebhookURLError, match="private or internal"),
    ):
        validate_webhook_url("https://internal.corp.example/hook")


def test_rejects_unresolvable_hostname() -> None:
    with (
        patch("src.utils.url_validation._resolve_host_ips", return_value=[]),
        pytest.raises(UnsafeWebhookURLError, match="could not be resolved"),
    ):
        validate_webhook_url("https://does-not-resolve.invalid/hook")


def test_strips_whitespace() -> None:
    public_ip = ipaddress.ip_address("1.1.1.1")

    with patch("src.utils.url_validation._resolve_host_ips", return_value=[public_ip]):
        result = validate_webhook_url("  https://hooks.example.com/x  ")

    assert result == "https://hooks.example.com/x"


def test_rejects_blocked_metadata_hostname() -> None:
    with pytest.raises(UnsafeWebhookURLError, match="not allowed"):
        validate_webhook_url("https://metadata.google.internal/computeMetadata/v1/")


def test_rejects_ipv4_unspecified_literal() -> None:
    with pytest.raises(UnsafeWebhookURLError, match="private or internal"):
        validate_webhook_url("https://0.0.0.0/hook")


def test_resolve_host_ips_dedupes_and_parses() -> None:
    import socket

    fake = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.2.3.4", 0)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.2.3.4", 0)),
        (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2001:db8::1", 0, 0, 0)),
    ]
    with patch("src.utils.url_validation.socket.getaddrinfo", return_value=fake):
        from src.utils.url_validation import _resolve_host_ips

        ips = _resolve_host_ips("example.com")
    assert len(ips) == 2


def test_resolve_host_ips_handles_gaierror() -> None:
    import socket

    with patch(
        "src.utils.url_validation.socket.getaddrinfo",
        side_effect=socket.gaierror("fail"),
    ):
        from src.utils.url_validation import _resolve_host_ips

        assert _resolve_host_ips("nope.invalid") == []
