"""Read-only DataCite and Crossref DOI metadata service."""

from dataclasses import dataclass
from functools import partial
from threading import Lock
from time import monotonic
from urllib.parse import quote, unquote

import requests

from .identifiers import DOI, normalize_pid
from .vocabulary.base import (
    InvalidVocabularyInput,
    VocabularyError,
    VocabularyProviderError,
    get_json,
)

@dataclass(frozen=True, slots=True)
class ResourceMetadata:
    title: str
    provider: str
    resource_type: str


def _datacite(payload):
    data = payload.get("data")
    attributes = data.get("attributes") if isinstance(data, dict) else None
    if not isinstance(attributes, dict):
        return None
    titles = attributes.get("titles")
    types = attributes.get("types")
    return _metadata(
        next((item.get("title") for item in titles
              if isinstance(item, dict) and isinstance(item.get("title"), str)), "")
        if isinstance(titles, list) else "",
        "DataCite", types.get("resourceTypeGeneral") if isinstance(types, dict) else "",
    )


def _crossref(payload):
    message = payload.get("message")
    if not isinstance(message, dict):
        return None
    titles = message.get("title")
    return _metadata(titles[0] if isinstance(titles, list) and titles else "",
                     "Crossref", message.get("type"))


def _metadata(title, provider, resource_type):
    title = " ".join(title.split())[:500] if isinstance(title, str) else ""
    resource_type = resource_type if isinstance(resource_type, str) else ""
    if title or resource_type:
        return ResourceMetadata(title, provider, resource_type)
    return None


DOI_PROVIDERS = (
    ("https://api.datacite.org/dois/", _datacite),
    ("https://api.crossref.org/works/", _crossref),
)


class LookupBusy(VocabularyError):
    """The worker's rate limit or concurrent lookup limit was reached."""


class DoiLookup:
    """Fixed-endpoint lookup with a bounded worker-wide request rate."""

    def __init__(self, http_get=requests.get):
        self.http_get = partial(http_get, allow_redirects=False)
        self.lock = Lock()
        self.next_request = 0.0

    def lookup(self, identifier):
        normalized = normalize_pid(identifier, DOI)
        if not normalized:
            raise InvalidVocabularyInput("Invalid DOI")
        if not self.lock.acquire(blocking=False):
            raise LookupBusy()
        try:
            now = monotonic()
            if now < self.next_request:
                raise LookupBusy()
            self.next_request = now + 1.0
            # Keep the DOI prefix separator literal for provider routes.
            prefix, _, suffix = normalized[0][len(DOI):].partition("/")
            suffix = unquote(suffix)
            if suffix in {".", ".."}:
                return None
            path = prefix + "/" + quote(suffix, safe="")
            failure = None
            for base, parse in DOI_PROVIDERS:
                try:
                    payload = get_json(
                        self.http_get, base + path, params=None, timeout=(2, 3),
                    )
                except VocabularyProviderError as exc:
                    if exc.status_code != 404:
                        failure = exc
                    continue
                except VocabularyError as exc:
                    failure = exc
                    continue
                metadata = parse(payload)
                if metadata:
                    return metadata
            if failure:
                raise failure
            return None
        finally:
            self.lock.release()


# Shared by Core and any registry-specific projection in the same worker.
doi_lookup = DoiLookup()
