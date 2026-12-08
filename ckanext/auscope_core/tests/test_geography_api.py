"""Geographic search HTTP contract using the real Core blueprint."""

from types import SimpleNamespace

from bs4 import BeautifulSoup
import ckan.plugins.toolkit as toolkit
import pytest
import requests

from ckanext.auscope_core.services.vocabulary.base import VocabularyProviderError
from ckanext.auscope_core.services.vocabulary.nominatim import (
    PREFIX,
    GeographicRateLimit,
)
from ckanext.auscope_core.views import geography


pytestmark = [
    pytest.mark.ckan_config("ckan.plugins", "auscope_core"),
    pytest.mark.usefixtures("with_plugins"),
]
ROUTE = "/api/auscope-core/v1/geography/search"


def test_requires_signed_in_user(app):
    response = app.get(f"{ROUTE}?q=Perth")
    assert response.status_code == 401
    assert response.json["error"]["code"] == "sign_in_required"


def test_disabled_by_default(app, monkeypatch):
    monkeypatch.setattr(geography.toolkit, "g", SimpleNamespace(user="editor"))
    response = app.get(f"{ROUTE}?q=Perth")
    assert response.status_code == 503
    assert response.json["error"]["code"] == "search_disabled"


def test_returns_items_and_shared_rate_limit(app, monkeypatch):
    monkeypatch.setattr(geography.toolkit, "g", SimpleNamespace(user="editor"))
    monkeypatch.setattr(geography, "search_enabled", lambda config: True)
    monkeypatch.setattr(geography, "connect_to_redis", lambda: None)

    class Search:
        def __init__(self, *args):
            pass

        def search(self, query, **kwargs):
            if query == "rate":
                raise GeographicRateLimit(15)
            if query == "timeout":
                raise VocabularyProviderError("offline") from requests.Timeout()
            return []

    monkeypatch.setattr(geography, "NominatimSearch", Search)
    assert app.get(f"{ROUTE}?q=Perth").json == {"items": []}
    response = app.get(f"{ROUTE}?q=rate")
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "15"
    assert response.json["error"]["code"] == "rate_limited"
    response = app.get(f"{ROUTE}?q=timeout")
    assert response.status_code == 504
    assert response.json["error"]["code"] == "provider_timeout"


@pytest.mark.parametrize("enabled", [False, True])
def test_picker_renders_in_composite_with_saved_selection(app, monkeypatch, enabled):
    if enabled:
        monkeypatch.setitem(
            toolkit.config, f"{PREFIX}.base_url", "https://search.example.test"
        )
    name = "places-__index__-id"
    with app.flask_app.test_request_context("/dataset/edit/example"):
        markup = toolkit.render(
            "snippets/auscope_core/geographic_location_picker.html",
            extra_vars={
                "name": name,
                "label": "Location",
                "selection": {
                    "id": "https://www.openstreetmap.org/relation/80500",
                    "label": "Australia & islands",
                },
                "output_fields": {"label": "places-__index__-label"},
                "required": True,
                "errors": ["Check the location."],
            },
        )
    picker = BeautifulSoup(markup, "html.parser").select_one("[data-search-endpoint]")
    assert picker.select_one("[data-location-search]") is not None
    assert picker["data-search-endpoint"] == (ROUTE if enabled else "")
    status = picker.select_one("[data-location-status]")
    assert ("not configured" in status.text) is not enabled
    locator = "[data-location-link-details] [data-location-uri]"
    assert picker.select_one(locator) is not None
    assert picker.select_one("[data-location-value]")["name"] == name
    label = picker.select_one("[data-location-output=label]")
    assert label["name"] == "places-__index__-label"
    assert label["value"] == "Australia & islands"
    query = picker.select_one("[data-location-query]")
    assert picker.select_one("label")["for"] == query["id"]
    assert query["aria-required"] == "true"
    attribution = picker.select_one('a[href="https://www.openstreetmap.org/copyright"]')
    assert attribution["target"] == "_blank"
    assert attribution["rel"] == ["noopener", "noreferrer"]
    object_link = picker.select_one("[data-location-object]")
    assert object_link["target"] == "_blank"
    assert object_link["rel"] == ["noopener", "noreferrer"]
    assert picker.select_one("[data-location-remove]") is not None
