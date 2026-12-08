"""Same-origin HTTP API for user-triggered geographic search."""

from ckan.lib.redis import connect_to_redis
import ckan.plugins.toolkit as toolkit
from flask import Blueprint, jsonify, request
import requests

from ..services.vocabulary.base import (
    InvalidVocabularyInput,
    VocabularyProviderError,
    VocabularyResponseError,
)
from ..services.vocabulary.nominatim import (
    GeographicRateLimit,
    NominatimSearch,
    search_enabled,
)

blueprint = Blueprint("auscope_core_geography", __name__)


def _error(code, message, status):
    return jsonify(error={"code": code, "message": message}), status


@blueprint.get("/api/auscope-core/v1/geography/search")
def geographic_search():
    if not getattr(toolkit.g, "user", None):
        return _error("sign_in_required", "Sign in to search for locations.", 401)
    if not search_enabled(toolkit.config):
        return _error("search_disabled", "Location search is disabled.", 503)
    try:
        items = NominatimSearch(toolkit.config, connect_to_redis()).search(
            request.args.get("q"),
            language=request.args.get("language"),
            limit=request.args.get("limit"),
        )
    except InvalidVocabularyInput as error:
        return _error("invalid_input", str(error), 400)
    except GeographicRateLimit as error:
        response, status = _error(
            "rate_limited", "Search is busy. Wait a moment and try again.", 429
        )
        response.headers["Retry-After"] = str(error.retry_after)
        return response, status
    except VocabularyProviderError as error:
        if isinstance(error.__cause__, requests.Timeout):
            return _error("provider_timeout", "The location search timed out.", 504)
        return _error("provider_unavailable", "Location search is unavailable.", 503)
    except VocabularyResponseError:
        return _error(
            "invalid_provider_response", "Location search is unavailable.", 502
        )
    return jsonify(items=items)
