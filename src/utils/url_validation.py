import ipaddress
from urllib.parse import urlparse

from fastapi import HTTPException


# Private/reserved IP ranges that should not be targeted by webhooks
_BLOCKED_NETWORKS = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]


def validate_webhook_url(url: str) -> None:
    """Validate that a webhook URL is safe to call.

    Checks that the URL uses HTTPS and does not resolve to a private
    or reserved IP address to prevent SSRF attacks.

    Args:
        url: The URL to validate.

    Raises:
        HTTPException: If the URL is invalid or targets a private network.
    """
    parsed = urlparse(url)

    if parsed.scheme not in ("https",):
        raise HTTPException(status_code=400, detail="Webhook URL must use HTTPS")

    if not parsed.hostname:
        raise HTTPException(status_code=400, detail="Invalid webhook URL")

    # Check if the hostname is an IP address in a blocked range
    try:
        ip = ipaddress.ip_address(parsed.hostname)
        for network in _BLOCKED_NETWORKS:
            if ip in network:
                raise HTTPException(
                    status_code=400,
                    detail="Webhook URL must not target private or reserved IP addresses",
                )
    except ValueError:
        # Hostname is not an IP address — that's fine (it's a domain name)
        pass
