"""Syntax and canonical resolver URLs for persistent resource identifiers."""

from datetime import datetime
import re
from urllib.parse import unquote

from .urls import INVALID_URL, website_url

DOI = "https://doi.org/"
HANDLE = "https://hdl.handle.net/"
RRID = "https://scicrunch.org/resolver/"
ARCHIVE = "https://web.archive.org/"
DOI_PATTERN = re.compile(r"10\.[0-9]+(?:\.[0-9]+)*/[^?#]+", re.ASCII)
HANDLE_PATTERN = re.compile(r"[0-9]+(?:\.[0-9]+)*/[^?#]+", re.ASCII)
RRID_PATTERN = re.compile(r"(RRID:)([A-Z0-9]+_[A-Z0-9_.:-]+)", re.IGNORECASE | re.ASCII)
ARCHIVE_PATTERN = re.compile(r"web/([0-9]{14})/(https?://.+)", re.IGNORECASE | re.ASCII)
RESOLVERS = (
    (DOI, r"(?:(?:dx\.)?doi\.org/|doi:)"),
    (HANDLE, r"(?:(?:hdl\.)?handle\.net/|hdl:)"),
    (RRID, r"scicrunch\.org/resolver/"),
    (ARCHIVE, r"web\.archive\.org/"),
)


def normalize_pid(value, scheme=None):
    """Return (canonical URI, resolver scheme), or None for invalid input."""
    value = value.strip() if isinstance(value, str) else ""
    value = re.sub(r"^(doi:|hdl:)\s+", r"\1", value, flags=re.IGNORECASE)
    if not value or INVALID_URL.search(value):
        return None
    explicit = None
    for resolver, alias in RESOLVERS:
        match = re.match(r"(?:https?://)?" + alias, value, re.IGNORECASE)
        if match:
            explicit = resolver
            value = value[match.end():]
            break
    scheme = DOI if scheme == "https://dx.doi.org/" else scheme
    if explicit and scheme and explicit != scheme:
        return None
    scheme = explicit or scheme
    if not scheme:
        if DOI_PATTERN.fullmatch(value):
            scheme = DOI
        elif HANDLE_PATTERN.fullmatch(value):
            scheme = HANDLE
        elif RRID_PATTERN.fullmatch(value):
            scheme = RRID
    if scheme == DOI and DOI_PATTERN.fullmatch(value):
        return DOI + value, DOI
    if scheme == HANDLE and HANDLE_PATTERN.fullmatch(value):
        return HANDLE + value, HANDLE
    if scheme == RRID and (match := RRID_PATTERN.fullmatch(value)):
        return RRID + "RRID:" + match[2], RRID
    if scheme == ARCHIVE and (match := ARCHIVE_PATTERN.fullmatch(value)):
        try:
            datetime.strptime(match[1], "%Y%m%d%H%M%S")
        except ValueError:
            return None
        if website_url(match[2]):
            return ARCHIVE + "web/" + match[1] + "/" + match[2], ARCHIVE
    return None


def pid_key(identifier, scheme):
    if scheme in {DOI, HANDLE}:
        identifier = unquote(identifier, errors="surrogateescape")
    return identifier.casefold() if scheme == DOI else identifier
