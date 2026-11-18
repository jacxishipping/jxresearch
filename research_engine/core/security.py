"""Security controls: SSRF protection, URL canonicalization, prompt-injection sanitization, and secret masking."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import re
import socket
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from research_engine.core.exceptions import SecurityViolationError

BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata",
    "169.254.169.254",
    "0.0.0.0",
}

ALLOWED_SCHEMES = {"http", "https"}

TRACKING_QUERY_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "ref",
}

PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+in\s+developer\s+mode", re.IGNORECASE),
    re.compile(r"override\s+approval\s+requirements?", re.IGNORECASE),
    re.compile(r"<\s*/?(system|assistant|tool_call)\s*>", re.IGNORECASE),
]


def _is_disallowed_ip(ip_str: str) -> bool:
    """Return True if IP address is private, loopback, link-local, multicast, or reserved."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    return any(
        (
            ip_obj.is_private,
            ip_obj.is_loopback,
            ip_obj.is_link_local,
            ip_obj.is_multicast,
            ip_obj.is_reserved,
            ip_obj.is_unspecified,
        )
    )


def validate_public_url(url: str, resolve_dns: bool = False) -> str:
    """Validate URL scheme, host, and SSRF boundaries. Returns canonicalized URL."""
    if not url or not isinstance(url, str):
        raise SecurityViolationError("URL must be a non-empty string")

    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise SecurityViolationError(f"Unsupported URL scheme: {parsed.scheme}")

    if not parsed.netloc or not parsed.hostname:
        raise SecurityViolationError("URL must contain a valid hostname")

    if parsed.username or parsed.password:
        raise SecurityViolationError("URLs with embedded credentials are prohibited")

    hostname = parsed.hostname.lower().rstrip(".")
    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(".internal") or hostname.endswith(".local"):
        raise SecurityViolationError(f"Blocked internal/metadata hostname: {hostname}")

    # Direct IP literal check
    try:
        ipaddress.ip_address(hostname)
        if _is_disallowed_ip(hostname):
            raise SecurityViolationError(f"Blocked non-public IP address: {hostname}")
    except ValueError:
        pass

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
            for info in infos:
                resolved_ip = str(info[4][0])
                if _is_disallowed_ip(resolved_ip):
                    raise SecurityViolationError(
                        f"Hostname {hostname} resolved to restricted IP {resolved_ip}"
                    )
        except socket.gaierror as exc:
            raise SecurityViolationError(f"DNS resolution failed for {hostname}") from exc

    return canonicalize_url(url)


def canonicalize_url(url: str) -> str:
    """Normalize scheme, host, trailing slash, fragment, and tracking parameters."""
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    if (scheme == "http" and netloc.endswith(":80")) or (
        scheme == "https" and netloc.endswith(":443")
    ):
        netloc = netloc.rsplit(":", 1)[0]

    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    filtered_params = [
        (k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in TRACKING_QUERY_PARAMS
    ]
    filtered_params.sort(key=lambda item: item[0])
    query = urlencode(filtered_params)

    return urlunparse((scheme, netloc, path, "", query, ""))


def sanitize_untrusted_text(text: str) -> tuple[str, list[str]]:
    """Strip or neutralize common prompt-injection markers from external web content.

    Returns (sanitized_text, detected_flags).
    """
    flags: list[str] = []
    sanitized = text
    for pattern in PROMPT_INJECTION_PATTERNS:
        if pattern.search(sanitized):
            flags.append(pattern.pattern)
            sanitized = pattern.sub("[REDACTED_UNTRUSTED_DIRECTIVE]", sanitized)
    return sanitized, flags


def hash_api_key(raw_key: str, pepper: str) -> str:
    """Compute HMAC-SHA256 digest of a service API key."""
    return hmac.new(pepper.encode("utf-8"), raw_key.encode("utf-8"), hashlib.sha256).hexdigest()


def compute_sha256(content: bytes | str) -> str:
    """Compute SHA-256 hex digest for deduplication and provenance."""
    data = content.encode("utf-8") if isinstance(content, str) else content
    return hashlib.sha256(data).hexdigest()
