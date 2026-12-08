"""Mock Nominatim and Redis without sending provider requests."""

import json

import pytest
from redis.exceptions import ConnectionError
import requests

from ckanext.auscope_core.services.vocabulary.base import (
    InvalidVocabularyInput,
    VocabularyConfigurationError,
    VocabularyProviderError,
    VocabularyResponseError,
)
from ckanext.auscope_core.services.vocabulary.nominatim import (
    PREFIX,
    GeographicRateLimit,
    NominatimSearch,
    normalize_osm_id,
    search_enabled,
    validate_geography_configuration,
)


class Redis:
    def __init__(self):
        self.values = {}
        self.expiries = {}

    def get(self, key):
        return self.values.get(key)

    def ttl(self, key):
        return self.expiries.get(key, -2)

    def set(self, key, value, *, ex=None, px=None, nx=False):
        if nx and key in self.values:
            return False
        self.values[key] = value
        self.expiries[key] = ex
        return True


class Response:
    def __init__(self, body, status=200, headers=None):
        self.status_code = status
        self.body = body
        self.headers = headers or {}
        self.closed = False

    def iter_content(self, chunk_size):
        yield json.dumps(self.body).encode()

    def close(self):
        self.closed = True


@pytest.fixture
def config():
    return {
        f"{PREFIX}.base_url": "https://search.example.test/nominatim",
        f"{PREFIX}.user_agent": "AuScope-tests (https://example.test)",
        f"{PREFIX}.allow_public_nominatim": False,
        f"{PREFIX}.cache_slots": 3,
        f"{PREFIX}.cache_ttl_seconds": 60,
        f"{PREFIX}.min_interval_ms": 1000,
        "ckanext.auscope_core.vocabulary.connect_timeout_seconds": 2,
        "ckanext.auscope_core.vocabulary.read_timeout_seconds": 4,
        "ckanext.auscope_core.vocabulary.max_response_bytes": 4000,
    }


@pytest.mark.parametrize(("raw", "canonical"), [
    (" node/42 ", "node/42"),
    ("http://openstreetmap.org/way/123/", "way/123"),
    ("https://www.openstreetmap.org/relation/80500", "relation/80500"),
])
def test_offline_identifier_forms(raw, canonical):
    assert normalize_osm_id(raw) == "https://www.openstreetmap.org/" + canonical


@pytest.mark.parametrize("raw", [
    "42", "node/0", "way/-1", "relation/01", "node/123?extra",
    "https://www.openstreetmap.org/way/1#map=8",
    "https://nominatim.openstreetmap.org/ui/details.html?place_id=1",
    "https://www.openstreetmap.org.example.org/node/1",
    "https://www.openstreetmap.org@evil.example/node/1",
])
def test_invalid_identifiers(raw):
    with pytest.raises(InvalidVocabularyInput):
        normalize_osm_id(raw)


def test_blank_endpoint_and_public_opt_in(config):
    config[f"{PREFIX}.base_url"] = ""
    assert not search_enabled(config)
    config[f"{PREFIX}.base_url"] = "https://NOMINATIM.openstreetmap.org."
    assert not search_enabled(config)
    with pytest.raises(VocabularyConfigurationError, match="disabled"):
        NominatimSearch(config, Redis())
    config[f"{PREFIX}.allow_public_nominatim"] = True
    assert search_enabled(config)
    config[f"{PREFIX}.min_interval_ms"] = 999
    assert not search_enabled(config)
    with pytest.raises(VocabularyConfigurationError, match="1000 ms"):
        validate_geography_configuration(config, {
            "connect_timeout": 2, "read_timeout": 3, "default_limit": 10,
            "max_limit": 40, "max_response_bytes": 1000,
        })


def test_normalises_filtered_results_and_uses_shared_cache_and_limit(config):
    perth = {
        "name": "Perth", "category": "place", "type": "city",
        "osm_type": "node", "osm_id": "1", "place_id": 777,
        "lat": "1", "boundingbox": ["1", "2", "3", "4"],
        "address": {"state": "Western Australia", "country": "Australia"},
    }
    response = Response([
        perth, perth, {**perth, "name": "Perth", "osm_id": 2,
                       "address": {"state": "Scotland", "country": "United Kingdom"}},
        {**perth, "name": "Australia", "category": "boundary", "type": "administrative",
         "addresstype": "country", "osm_type": "relation", "osm_id": 80500},
        {**perth, "name": "Mountain", "category": "natural", "type": "peak",
         "osm_type": "way", "osm_id": 3},
        {**perth, "osm_id": None}, {**perth, "type": "postcode"}, {},
    ])
    calls = []

    def get(url, **kwargs):
        calls.append((url, kwargs))
        return response

    redis = Redis()
    client = NominatimSearch(config, redis, http_get=get)
    results = client.search("Perth", language="en-AU")
    assert results[0] == {
        "id": "https://www.openstreetmap.org/node/1",
        "schema_uri": "https://www.openstreetmap.org/",
        "label": "Perth", "type": "city",
        "region": "Western Australia", "country": "Australia",
    }
    assert results[1]["country"] == "United Kingdom"
    assert results[2]["type"] == "country"
    assert results[3]["id"] == "https://www.openstreetmap.org/way/3"
    assert len(results) == 4
    assert response.closed

    worker = NominatimSearch(config, redis, http_get=get)
    assert worker.search("Perth", language="en-au") == results
    with pytest.raises(GeographicRateLimit):
        worker.search("Perth", language="fr")
    assert len(calls) == 1
    url, options = calls[0]
    assert url == "https://search.example.test/nominatim/search"
    assert options["params"]["accept-language"] == "en-au"
    assert options["params"]["addressdetails"] == 1
    assert options["headers"]["User-Agent"] == config[f"{PREFIX}.user_agent"]
    assert options["allow_redirects"] is False


def test_bounded_cache_and_empty_results(config):
    config[f"{PREFIX}.cache_slots"] = 1
    redis = Redis()
    client = NominatimSearch(config, redis, http_get=lambda *a, **kw: Response([]))
    assert client.search("first") == []
    redis.values.pop(client.RATE_KEY)
    assert client.search("second") == []
    assert len([name for name in redis.values if ":cache:" in name]) == 1
    assert client.search("second") == []
    with pytest.raises(GeographicRateLimit):
        client.search("first")


def test_upstream_rate_limit_applies_to_other_workers(config):
    response = Response([], status=429, headers={"Retry-After": "15"})
    redis = Redis()
    client = NominatimSearch(config, redis, http_get=lambda *a, **kw: response)
    with pytest.raises(GeographicRateLimit) as error:
        client.search("first")
    assert error.value.retry_after == 15
    assert response.closed
    redis.values.pop(client.RATE_KEY)
    with pytest.raises(GeographicRateLimit) as error:
        client.search("second")
    assert error.value.retry_after == 15


def test_malformed_response_and_timeout(config):
    client = NominatimSearch(config, Redis(), http_get=lambda *a, **kw: Response({}))
    with pytest.raises(VocabularyResponseError):
        client.search("query")

    def timeout(*a, **kw):
        raise requests.Timeout()

    client = NominatimSearch(config, Redis(), http_get=timeout)
    with pytest.raises(VocabularyProviderError) as error:
        client.search("query")
    assert isinstance(error.value.__cause__, requests.Timeout)


def test_unavailable_redis_prevents_provider_requests(config):
    class FailedRedis:
        def get(self, key):
            raise ConnectionError()

    def unexpected(*a, **kw):
        pytest.fail("The provider was contacted without the shared limit")

    client = NominatimSearch(config, FailedRedis(), http_get=unexpected)
    with pytest.raises(VocabularyProviderError):
        client.search("query")
