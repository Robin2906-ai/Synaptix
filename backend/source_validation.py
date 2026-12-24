"""Bound and validate untrusted search provider records; no network access."""
import ipaddress
import math
import re
from urllib.parse import urlsplit


def public_http_url(value):
    """Reject unsafe link schemes, credentials and obvious private destinations.

    This is not DNS/redirect validation or an SSRF boundary. The app does not
    directly fetch these URLs; Tavily performs extraction externally.
    """
    if not isinstance(value, str) or not value or len(value) > 4000:
        return False
    if value != value.strip() or any(ord(c) < 33 or ord(c) == 127 for c in value) or "\\" in value:
        return False
    try:
        parsed = urlsplit(value)
        host = (parsed.hostname or "").rstrip(".").lower()
        if parsed.scheme not in {"http", "https"} or not host or parsed.username is not None or parsed.password is not None:
            return False
        if parsed.port not in {None, 80, 443}:
            return False
        try:
            return ipaddress.ip_address(host).is_global
        except ValueError:
            return bool(re.fullmatch(r"[a-z0-9.-]+", host)) and not host.replace(".", "").isdigit() and "." in host and not host.endswith((".localhost", ".local", ".internal", ".home", ".lan"))
    except (ValueError, UnicodeError):
        return False


def clean_web_result(item):
    if not isinstance(item, dict) or not public_http_url(item.get("url")):
        return None
    title, content = item.get("title"), item.get("content")
    title = title.strip()[:500] if isinstance(title, str) else ""
    content = content.strip()[:16000] if isinstance(content, str) else ""
    try:
        score = float(item.get("score", 0))
    except (ValueError, TypeError, OverflowError):
        score = 0.0
    if not math.isfinite(score):
        score = 0.0
    return {"url": item["url"], "title": title, "content": content,
            "score": min(1.0, max(0.0, score))}
