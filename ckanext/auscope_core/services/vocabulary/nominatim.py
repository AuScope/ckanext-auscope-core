"""Named-place search and local validation of OpenStreetMap identifiers."""

from functools import partial
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit

from redis.exceptions import RedisError
import requests

from .base import (
    InvalidVocabularyInput,
    VocabularyConfigurationError,
    VocabularyProviderError,
    get_json,
    validate_client_configuration,
    validate_limit,
    validate_query,
)

PREFIX = "ckanext.auscope_core.geography"
SCHEMA_URI = "https://www.openstreetmap.org/"
PUBLIC_HOST = "nominatim.openstreetmap.org"
MAX_LIMIT = 40
IDENTIFIER = re.compile(
    r"(?:(?:https?://)?(?:www\.)?openstreetmap\.org/)?"
    r"(node|way|relation)/([1-9][0-9]{0,18})/?",
    re.IGNORECASE | re.ASCII,
)
PLACE_TYPES = set("""
    country state province region county municipality city town village hamlet
    suburb borough city_district district quarter neighbourhood locality
    isolated_dwelling
    island islet archipelago continent
""".split())
FEATURE_TYPES = {
    "natural": set("""
        bay cape canyon cave_entrance cliff coastline glacier headland hill lake
        mountain_range peak peninsula ridge saddle spring strait valley volcano
        water wetland wood
    """.split()),
    "waterway": {"river", "stream", "canal", "waterfall"},
    "leisure": {"nature_reserve", "park"},
    "boundary": {"national_park", "protected_area"},
    "historic": {"archaeological_site"},
    "landuse": {"forest", "reservoir"},
}


def normalize_osm_id(value: object) -> str:
    """Accept OSM object URLs or typed paths that can be validated offline."""
    match = IDENTIFIER.fullmatch(value.strip()) if isinstance(value, str) else None
    if match is None:
        raise InvalidVocabularyInput(
            "Enter an OpenStreetMap node, way or relation URL."
        )
    kind, identifier = match.groups()
    return f"{SCHEMA_URI}{kind.lower()}/{identifier}"


def _text(value):
    return value.strip()[:300] if isinstance(value, str) else ""


def _entry(item):
    if not isinstance(item, dict):
        return None
    kind = _text(item.get("category"))
    feature_type = _text(item.get("type"))
    if kind == "place":
        if feature_type not in PLACE_TYPES:
            return None
    elif kind == "boundary" and feature_type == "administrative":
        address_type = _text(item.get("addresstype"))
        feature_type = (
            address_type if address_type in PLACE_TYPES else "administrative_region"
        )
    elif feature_type not in FEATURE_TYPES.get(kind, ()):
        return None
    label = _text(item.get("name"))
    if not label:
        return None
    number = item.get("osm_id")
    if type(number) not in (int, str):
        return None
    try:
        identifier = normalize_osm_id(f"{item.get('osm_type')}/{number}")
    except InvalidVocabularyInput:
        return None
    address = item.get("address")
    address = address if isinstance(address, dict) else {}
    region = next(
        (value for key in ("state", "province", "region", "state_district", "county")
         if (value := _text(address.get(key))) and value != label),
        "",
    )
    return {
        "id": identifier,
        "schema_uri": SCHEMA_URI,
        "label": label,
        "type": feature_type,
        "region": region,
        "country": _text(address.get("country")),
    }


def validate_geography_configuration(config, common):
    """Validate bounded search settings, even when the feature is disabled."""
    for name, maximum in (
        ("cache_slots", 4096), ("cache_ttl_seconds", 86400), ("min_interval_ms", 60000)
    ):
        value = config[f"{PREFIX}.{name}"]
        if type(value) is not int or not 1 <= value <= maximum:
            raise VocabularyConfigurationError(f"{PREFIX}.{name} must be 1–{maximum}")
    base_url = config[f"{PREFIX}.base_url"]
    if not base_url:
        return
    validate_client_configuration(urls={"geography.base_url": base_url}, **common)
    url = urlsplit(base_url)
    if url.username is not None or url.password is not None:
        raise VocabularyConfigurationError(
            "geography.base_url must not contain credentials"
        )
    if url.hostname.rstrip(".") == PUBLIC_HOST:
        if not config[f"{PREFIX}.allow_public_nominatim"]:
            return
        if url.scheme != "https" or config[f"{PREFIX}.min_interval_ms"] < 1000:
            raise VocabularyConfigurationError(
                "Public Nominatim requires HTTPS and an interval of at least 1000 ms"
            )
    agent = config[f"{PREFIX}.user_agent"]
    if not agent.strip() or not agent.isascii() or not agent.isprintable():
        raise VocabularyConfigurationError(
            "Configure an identifying geography.user_agent before enabling search"
        )


def search_enabled(config):
    base_url = config[f"{PREFIX}.base_url"]
    if not base_url:
        return False
    url = urlsplit(base_url)
    if url.hostname.rstrip(".") != PUBLIC_HOST:
        return True
    return (
        config[f"{PREFIX}.allow_public_nominatim"]
        and url.scheme == "https"
        and config[f"{PREFIX}.min_interval_ms"] >= 1000
    )


class GeographicRateLimit(VocabularyProviderError):
    def __init__(self, retry_after):
        super().__init__("geographic search rate limit reached", status_code=429)
        self.retry_after = retry_after


class NominatimSearch:
    """Use CKAN's shared Redis for bounded result storage and upstream admission."""

    RATE_KEY = "auscope-core:geography:rate"
    COOLDOWN_KEY = "auscope-core:geography:cooldown"

    def __init__(self, config, redis, *, http_get=requests.get):
        if not search_enabled(config):
            raise VocabularyConfigurationError("Geographic search is disabled")
        self.base_url = config[f"{PREFIX}.base_url"].rstrip("/")
        self.redis = redis
        self.http_get = http_get
        self.agent = config[f"{PREFIX}.user_agent"]
        self.slots = config[f"{PREFIX}.cache_slots"]
        self.ttl = config[f"{PREFIX}.cache_ttl_seconds"]
        self.interval = config[f"{PREFIX}.min_interval_ms"]
        vocabulary = "ckanext.auscope_core.vocabulary"
        self.timeout = (
            config[f"{vocabulary}.connect_timeout_seconds"],
            config[f"{vocabulary}.read_timeout_seconds"],
        )
        self.max_bytes = config[f"{vocabulary}.max_response_bytes"]

    def search(self, query, *, language=None, limit=None):
        query = validate_query(query)
        limit = validate_limit(limit, 10, MAX_LIMIT)
        if language and not re.fullmatch(
            r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8}){0,4}", language
        ):
            raise InvalidVocabularyInput("Invalid search language.")
        language = language.lower() if language else ""
        key = sha256(
            json.dumps([self.base_url, query, language, limit]).encode("utf-8")
        ).hexdigest()
        # Fixed hash slots bound the number of cached responses. The full key
        # distinguishes colliding queries and lives only as long as the response.
        slot = f"auscope-core:geography:cache:v1:{int(key, 16) % self.slots}"
        try:
            saved = self.redis.get(slot)
            if saved:
                saved_key, items = json.loads(saved)
                if saved_key == key:
                    return items
            cooldown = self.redis.ttl(self.COOLDOWN_KEY)
            if cooldown >= 0:
                raise GeographicRateLimit(max(1, cooldown))
            if not self.redis.set(self.RATE_KEY, "1", nx=True, px=self.interval):
                raise GeographicRateLimit(max(1, (self.interval + 999) // 1000))
        except RedisError as error:
            raise VocabularyProviderError("geographic search is unavailable") from error
        try:
            items = self._search_provider(query, language, limit)
        except GeographicRateLimit as error:
            self._remember(self.COOLDOWN_KEY, "1", error.retry_after)
            raise
        self._remember(slot, json.dumps([key, items]), self.ttl)
        return items

    def _remember(self, key, value, ttl):
        try:
            self.redis.set(key, value, ex=ttl)
        except RedisError:
            # Admission already succeeded. A failed cache write cannot expose
            # a request that bypasses the shared limiter.
            return

    def _search_provider(self, query, language, limit):
        params = {"q": query, "format": "jsonv2", "addressdetails": 1, "limit": limit}
        if language:
            params["accept-language"] = language

        def request(url, *, headers, **kwargs):
            response = self.http_get(
                url, headers={**headers, "User-Agent": self.agent}, **kwargs
            )
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After", "")
                response.close()
                delay = (
                    int(retry_after) if re.fullmatch(r"[0-9]{1,6}", retry_after) else 30
                )
                raise GeographicRateLimit(max(1, min(delay, 3600)))
            return response

        raw = get_json(
            partial(request, allow_redirects=False),
            f"{self.base_url}/search",
            params=params,
            timeout=self.timeout,
            max_response_bytes=self.max_bytes,
            expected_type=list,
        )
        entries = {}
        for item in raw[:MAX_LIMIT]:
            if (entry := _entry(item)) is not None:
                entries.setdefault(entry["id"], entry)
        return list(entries.values())[:limit]
