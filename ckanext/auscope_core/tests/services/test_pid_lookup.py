"""Tests for the shared PID syntax and DOI providers."""

import json

import pytest
import requests

from ckanext.auscope_core.services.doi import DoiLookup, LookupBusy
from ckanext.auscope_core.services.identifiers import (
    ARCHIVE, DOI, HANDLE, RRID, normalize_pid,
)
from ckanext.auscope_core.services.urls import website_url
from ckanext.auscope_core.services.vocabulary.base import VocabularyProviderError

SAMWISE = "10.7914/0zmj-7e94"


@pytest.mark.parametrize(("value", "scheme", "canonical"), [
    (SAMWISE, DOI, DOI + SAMWISE),
    ("http://dx.doi.org/" + SAMWISE, DOI, DOI + SAMWISE),
    ("10794/12345", HANDLE, HANDLE + "10794/12345"),
    ("https://hdl.handle.net/10.1234/xyz", HANDLE, HANDLE + "10.1234/xyz"),
    ("rrid:AB_2298772", RRID, RRID + "RRID:AB_2298772"),
    ("http://web.archive.org/web/20260219073130/https://www.raid.org/",
     ARCHIVE, ARCHIVE + "web/20260219073130/https://www.raid.org/"),
])
def test_normalizes_resource_identifiers(value, scheme, canonical):
    assert normalize_pid(value) == (canonical, scheme)
    assert normalize_pid(value, scheme) == (canonical, scheme)


def test_explicit_scheme_mismatch_and_invalid_links():
    assert normalize_pid(DOI + SAMWISE, HANDLE) is None
    assert normalize_pid(SAMWISE, HANDLE) == (HANDLE + SAMWISE, HANDLE)
    for url in ("javascript:alert(1)", "http://[", "https://user@example.test", "https://a:0"):
        assert website_url(url) is None


class Response:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self.headers = {}
        self.payload = payload

    def iter_content(self, chunk_size):
        return [json.dumps(self.payload).encode()]

    def close(self):
        pass


def test_lookup_prefers_datacite_and_limits_requests():
    requests_seen = []

    def get(url, **kwargs):
        requests_seen.append((url, kwargs))
        return Response(200, {"data": {"attributes": {
            "titles": [{"title": "SAMWISE"}],
            "types": {"resourceTypeGeneral": "Dataset"},
        }}})

    lookup = DoiLookup(get)
    metadata = lookup.lookup(SAMWISE)
    assert metadata.title == "SAMWISE"
    assert metadata.resource_type == "Dataset"
    assert requests_seen[0][0] == "https://api.datacite.org/dois/" + SAMWISE
    assert requests_seen[0][1]["allow_redirects"] is False
    assert requests_seen[0][1]["timeout"] == (2, 3)
    with pytest.raises(LookupBusy):
        lookup.lookup(SAMWISE)


def test_lookup_falls_back_to_crossref_and_handles_errors():
    def fallback(url, **kwargs):
        if url.startswith("https://api.datacite.org/"):
            raise requests.Timeout()
        return Response(200, {"message": {"title": ["An award"], "type": "grant"}})

    metadata = DoiLookup(fallback).lookup(SAMWISE)
    assert metadata.provider == "Crossref"
    assert metadata.resource_type == "grant"
    assert DoiLookup(lambda *args, **kwargs: Response(404)).lookup(SAMWISE) is None
    with pytest.raises(VocabularyProviderError):
        DoiLookup(lambda *args, **kwargs: Response(302)).lookup(SAMWISE)

