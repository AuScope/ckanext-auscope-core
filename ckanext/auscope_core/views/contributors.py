"""Versioned public-profile lookup for opt-in contributor pickers."""

from functools import lru_cache
import os

from flask import jsonify, request

from .vocabulary import blueprint, _handle_error
from ..services.vocabulary.base import VocabularyError, VocabularyProviderError
from ..services.vocabulary.orcid import OrcidProvider


@lru_cache(maxsize=1)
def _orcid():
    return OrcidProvider(
        os.getenv("AUSCOPE_ORCID_CLIENT_ID"),
        os.getenv("AUSCOPE_ORCID_CLIENT_SECRET"),
        environment=os.getenv("AUSCOPE_ORCID_ENVIRONMENT", "production"),
    )


PROVIDERS = {"orcid": _orcid}


@blueprint.get("/api/auscope-core/v1/contributors/<provider>")
def contributor_search(provider):
    return _respond(provider)


@blueprint.get("/api/auscope-core/v1/contributors/<provider>/lookup")
def contributor_lookup(provider):
    return _respond(provider, lookup=True)


def _respond(provider, *, lookup=False):
    if provider not in PROVIDERS:
        return jsonify(
            error={"code": "not_found", "message": "Unknown contributor provider."}
        ), 404
    try:
        client = PROVIDERS[provider]()
        if lookup:
            return jsonify(item=client.lookup(request.args.get("id")).as_dict())
        items = client.search(
            request.args.get("q"),
            affiliation=request.args.get("affiliation"),
            limit=request.args.get("limit"),
        )
        return jsonify(items=[item.as_dict() for item in items])
    except VocabularyError as error:
        if isinstance(error, VocabularyProviderError) and error.status_code == 429:
            return jsonify(
                error={
                    "code": "rate_limited",
                    "message": "ORCID lookup is temporarily unavailable.",
                }
            ), 429
        return _handle_error(error, provider)


def lookup_public_email(identifier):
    """Read a public address for consumers that enforce editor authorisation."""
    return _orcid().lookup(identifier).public_email
