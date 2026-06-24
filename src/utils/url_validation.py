"""URL validation helpers to prevent SSRF attacks."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

# Hostnames that must never be used as webhook targets.
_BLOCKED_HOSTNAMES = frozenset(
    {
        "localhost",
        "localhost.localdomain",
        "metadata.google.internal",
        "metadata",
    }
)


class UnsafeWebhookURLError(ValueError):
    """Raised when a webhook URL fails SSRF safety checks."""


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True if the IP is private, loopback, link-local, or otherwise unsafe."""
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
        or (ip.version == 4 and ip in ipaddress.ip_network("0.0.0.0/8"))
        # Cloud metadata / link-local range often used in SSRF payloads.
        or (ip.version == 4 and ip in ipaddress.ip_network("169.254.0.0/16"))
    )


def _resolve_host_ips(hostname: str) -> list[ipaddress.IPv4Address | ipaddress.IPv6Address]:
    """Resolve hostname to IP addresses. Empty list if resolution fails."""
    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return []

    ips: list[ipaddress.IPv4Address | ipaddress.IPv6Address] = []
    seen: set[str] = set()
    for entry in addr_info:
        sockaddr = entry[4]
        ip_str = sockaddr[0]
        if ip_str in seen:
            continue
        seen.add(ip_str)
        try:
            ips.append(ipaddress.ip_address(ip_str))
        except ValueError:
            continue
    return ips


def validate_webhook_url(url: str) -> str:
    """Validate that *url* is safe to use as an outbound webhook target.

    Requirements (CF-291):
    - Must be an absolute HTTPS URL.
    - Host must not be a blocked/internal hostname.
    - Host must not resolve to a private, loopback, link-local, or reserved IP.

    Returns the normalized URL string on success.
    Raises UnsafeWebhookURLError with a human-readable message on failure.
    """
    if not url or not url.strip():
        raise UnsafeWebhookURLError("Webhook URL is required")

    parsed = urlparse(url.strip())

    if parsed.scheme.lower() != "https":
        raise UnsafeWebhookURLError("Webhook URL must use HTTPS")

    if not parsed.hostname:
        raise UnsafeWebhookURLError("Webhook URL must include a hostname")

    # Disallow credentials in the URL (userinfo@host) — common SSRF bypass vector.
    if parsed.username is not None or parsed.password is not None:
        raise UnsafeWebhookURLError("Webhook URL must not contain credentials")

    hostname = parsed.hostname.lower().rstrip(".")

    if hostname in _BLOCKED_HOSTNAMES:
        raise UnsafeWebhookURLError("Webhook URL host is not allowed")

    # If the hostname is already an IP literal, validate it directly.
    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if _is_blocked_ip(literal_ip):
            raise UnsafeWebhookURLError("Webhook URL must not target private or internal addresses")
        return url.strip()

    # Resolve DNS and ensure no resolved address is internal/private.
    resolved_ips = _resolve_host_ips(hostname)
    if not resolved_ips:
        raise UnsafeWebhookURLError("Webhook URL hostname could not be resolved")

    for ip in resolved_ips:
        if _is_blocked_ip(ip):
            raise UnsafeWebhookURLError("Webhook URL must not target private or internal addresses")

    return url.strip()
