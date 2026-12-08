"""HTTP link validation shared by forms and provider clients."""

import re
from urllib.parse import urlsplit

INVALID_URL = re.compile(r'[\s\x00-\x1f\x7f<>"\\]|%(?![0-9a-fA-F]{2})')


def split_http_url(value):
    """Parse the scheme, hostname and port required by HTTP clients."""
    try:
        parts = urlsplit(value)
        port = parts.port
        if (parts.scheme in {"http", "https"} and parts.hostname
                and (port is None or port > 0)):
            return parts
    except ValueError:
        pass
    return None


def website_url(value):
    """Validate an external link and retain its original spelling."""
    value = value.strip() if isinstance(value, str) else ""
    if INVALID_URL.search(value):
        return None
    parts = split_http_url(value)
    if parts and parts.username is None and "%" not in parts.hostname:
        return value
    return None
