"""Public researcher discovery via the ORCID v3.0 API."""

from collections import OrderedDict, deque
from dataclasses import dataclass, field
import re
from threading import RLock
from time import monotonic

import requests

from .base import (
    InvalidVocabularyInput,
    VocabularyNotFound,
    VocabularyProviderError,
    VocabularyResponseError,
    get_json,
    validate_limit,
    validate_query,
)

HOSTS = {"production": "orcid.org", "sandbox": "sandbox.orcid.org"}
ORCID = re.compile(
    r"(?:(?:https?://)?(?P<host>(?:sandbox\.)?orcid\.org)/)?"
    r"(?P<digits>[0-9]{4}-?[0-9]{4}-?[0-9]{4}-?[0-9]{3}[0-9X])/?",
    re.IGNORECASE | re.ASCII,
)
QUERY_SPECIAL = re.compile(r'([+\-!(){}\[\]^"~*?:\\/|&])')


def normalize_orcid(value, *, environment=None):
    match = ORCID.fullmatch(value.strip()) if isinstance(value, str) else None
    if not match:
        raise InvalidVocabularyInput("Enter a valid ORCID iD.")
    host = (match["host"] or HOSTS[environment or "production"]).lower()
    if environment and host != HOSTS[environment]:
        raise InvalidVocabularyInput("Use an ORCID iD from the configured environment.")
    digits = match["digits"].replace("-", "").upper()
    total = 0
    for digit in digits[:-1]:
        total = (total + int(digit)) * 2
    if digits[-1] != "0123456789X"[(12 - total % 11) % 11]:
        raise InvalidVocabularyInput("The ORCID check digit is invalid.")
    return f"https://{host}/" + "-".join(digits[i : i + 4] for i in range(0, 16, 4))


def _phrase(value):
    return '"' + QUERY_SPECIAL.sub(r"\\\1", validate_query(value)) + '"'


def _object(value):
    return value if isinstance(value, dict) else {}


def _array(value):
    return value if isinstance(value, list) else []


def _text(value):
    if isinstance(value, dict):
        value = value.get("value")
    return value.strip() if isinstance(value, str) else ""


def _name(credit, given, family):
    return _text(credit) or " ".join(filter(None, map(_text, (given, family))))


def _public_email(person):
    emails = _array(_object(person.get("emails")).get("email"))
    public = [
        item
        for item in emails
        if isinstance(item, dict)
        and item.get("visibility") == "public"
        and item.get("verified") is True
        and _text(item.get("email"))
    ]
    preferred = next((item for item in public if item.get("primary") is True), None)
    return _text((preferred or (public[0] if public else {})).get("email")) or None


@dataclass(frozen=True)
class Researcher:
    id: str
    label: str
    affiliations: tuple[str, ...] = ()
    vocabulary: str = "ORCID"
    public_email: str | None = field(default=None, repr=False)

    def as_dict(self):
        return {
            "id": self.id,
            "label": self.label,
            "affiliations": list(self.affiliations),
            "description": ", ".join(self.affiliations),
            "vocabulary": self.vocabulary,
        }


class OrcidProvider:
    """One worker-scoped client with bounded public data and token caches."""

    def __init__(
        self,
        client_id,
        client_secret,
        *,
        environment="production",
        timeout=(3, 5),
        cache_ttl=300,
        get=None,
        post=None,
        clock=monotonic,
    ):
        if environment not in HOSTS or not client_id or not client_secret:
            raise VocabularyProviderError("ORCID lookup is not configured.")
        host = HOSTS[environment]
        self.environment = environment
        self.api = f"https://pub.{host}/v3.0"
        self.token_url = f"https://{host}/oauth/token"
        self.credentials = {
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "client_credentials",
            "scope": "/read-public",
        }
        self.timeout = timeout
        self.ttl = cache_ttl
        self.get = get or requests.get
        self.post = post or requests.post
        self.clock = clock
        self.lock = RLock()
        self.cache = OrderedDict()
        self.token = ""
        self.token_expiry = 0
        self.cooldown = 0
        self.requests = deque()

    def normalize(self, value):
        return normalize_orcid(value, environment=self.environment)

    def _public_token(self):
        with self.lock:
            if self.clock() < self.token_expiry:
                return self.token

            def request_token(url, **kwargs):
                return self.post(
                    url, data=self.credentials, allow_redirects=False, **kwargs
                )

            data = get_json(
                request_token,
                self.token_url,
                params=None,
                timeout=self.timeout,
                max_response_bytes=16_384,
            )
            token, age = data.get("access_token"), data.get("expires_in")
            if (
                not isinstance(token, str)
                or not token
                or not token.isascii()
                or any(char.isspace() for char in token)
                or type(age) is not int
                or age <= 0
            ):
                raise VocabularyResponseError("ORCID returned an invalid access token.")
            self.token = token
            self.token_expiry = self.clock() + age - min(60, age // 10)
            return token

    def _read(self, path, params=None):
        with self.lock:
            now = self.clock()
            while self.requests and self.requests[0] <= now - 1:
                self.requests.popleft()
            if len(self.requests) >= 12:
                raise VocabularyProviderError(
                    "ORCID lookup is temporarily limited.", status_code=429
                )
            self.requests.append(now)
        retry_after = 15

        def authorized_get(url, **kwargs):
            nonlocal retry_after
            kwargs["headers"]["Authorization"] = f"Bearer {self._public_token()}"
            response = self.get(url, allow_redirects=False, **kwargs)
            if response.status_code in (429, 503):
                header = response.headers.get("Retry-After", "")
                if header.isascii() and header.isdecimal():
                    retry_after = min(300, max(1, int(header[:6])))
            return response

        try:
            return get_json(
                authorized_get, self.api + path, params=params, timeout=self.timeout
            )
        except VocabularyProviderError as error:
            with self.lock:
                if error.status_code == 401:
                    self.token_expiry = 0
                if error.status_code in (429, 503):
                    self.cooldown = self.clock() + retry_after
            raise

    def _cached(self, key, load):
        with self.lock:
            now = self.clock()
            if key in self.cache:
                expires, value = self.cache.pop(key)
                if now < expires:
                    self.cache[key] = expires, value
                    return value
            if now < self.cooldown:
                raise VocabularyProviderError(
                    "ORCID lookup is temporarily limited.", status_code=429
                )
        value = load()
        with self.lock:
            if len(self.cache) >= 512:
                self.cache.popitem(last=False)
            self.cache[key] = (
                self.clock() + (self.ttl if value else min(self.ttl, 30)),
                value,
            )
        return value

    def search(self, query=None, *, affiliation=None, limit=None):
        limit = validate_limit(limit, 20, 50)
        if query and ORCID.fullmatch(query.strip()):
            return (self.lookup(query),)
        fields = []
        if query:
            phrase = _phrase(query)
            fields.append(
                f"(given-and-family-names:{phrase} OR credit-name:{phrase}"
                + ("" if affiliation else f" OR affiliation-org-name:{phrase}")
                + ")"
            )
        if affiliation:
            fields.append(f"affiliation-org-name:{_phrase(affiliation)}")
        if not fields:
            raise InvalidVocabularyInput(
                "Enter a researcher name, identifier or affiliation."
            )
        search = " AND ".join(fields)

        def load():
            data = self._read("/expanded-search/", {"q": search, "rows": limit})
            results = data.get("expanded-result")
            if "expanded-result" not in data or (
                results is not None and not isinstance(results, list)
            ):
                raise VocabularyResponseError("ORCID returned invalid search results.")
            items = {}
            for item in (results or [])[:limit]:
                try:
                    pid = self.normalize(item["orcid-id"])
                except (TypeError, KeyError, InvalidVocabularyInput):
                    continue
                institutions = item.get("institution-name")
                if not isinstance(institutions, list):
                    institutions = []
                affiliations = tuple(
                    dict.fromkeys(filter(None, map(_text, institutions)))
                )
                label = _name(
                    item.get("credit-name"),
                    item.get("given-names"),
                    item.get("family-names"),
                )
                items[pid] = Researcher(pid, label, affiliations)
            return tuple(items.values())

        return self._cached(("search", search, limit), load)

    def lookup(self, value):
        pid = self.normalize(value)
        short_id = pid.rsplit("/", 1)[-1]

        def load():
            try:
                data = self._read(f"/{short_id}/record")
            except VocabularyProviderError as error:
                if error.status_code == 404:
                    return None
                raise
            identifier = data.get("orcid-identifier") or {}
            if not isinstance(identifier, dict) or identifier.get("path") != short_id:
                raise VocabularyResponseError(
                    "ORCID returned an unexpected identifier."
                )
            person = _object(data.get("person"))
            name = _object(person.get("name"))
            label = _name(
                name.get("credit-name"),
                name.get("given-names"),
                name.get("family-name"),
            )
            affiliations = {}
            activities = _object(data.get("activities-summary"))
            for section in ("employment", "education", "qualification", "membership"):
                section_key = section + "s"
                groups = _object(activities.get(section_key))
                for group in _array(groups.get("affiliation-group")):
                    for summary in _array(_object(group).get("summaries")):
                        details = _object(_object(summary).get(section + "-summary"))
                        organisation = _object(details.get("organization"))
                        if affiliation := _text(organisation.get("name")):
                            affiliations[affiliation] = None
            return Researcher(
                pid, label, tuple(affiliations), public_email=_public_email(person)
            )

        researcher = self._cached(("lookup", pid), load)
        if researcher is None:
            raise VocabularyNotFound("ORCID iD was not found.")
        return researcher
