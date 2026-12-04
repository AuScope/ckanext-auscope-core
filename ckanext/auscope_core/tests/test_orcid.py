import json
from unittest.mock import Mock

import pytest
import requests

from ckanext.auscope_core.services.vocabulary.base import (
    InvalidVocabularyInput,
    VocabularyNotFound,
    VocabularyProviderError,
)
from ckanext.auscope_core.services.vocabulary.orcid import (
    OrcidProvider,
    normalize_orcid,
)


PID = "https://orcid.org/0000-0002-1825-0097"


def response(body, status=200, headers=None):
    result = Mock()
    result.status_code = status
    result.headers = headers or {}
    result.iter_content.return_value = [json.dumps(body).encode()]
    return result


@pytest.fixture
def client():
    get = Mock()
    post = Mock(
        return_value=response({"access_token": "test-token", "expires_in": 3600})
    )
    return OrcidProvider("client", "secret", get=get, post=post)


def test_normalization_and_environment():
    assert normalize_orcid(" 0000000218250097 ") == PID
    assert normalize_orcid("0000-0002-1694-233x").endswith("233X")
    assert normalize_orcid("0000000218250097", environment="sandbox") == PID.replace(
        "orcid.org",
        "sandbox.orcid.org",
    )
    for value in (
        "0000-0002-1825-0098",
        PID + "?query=x",
        "https://example.org/" + PID,
    ):
        with pytest.raises(InvalidVocabularyInput):
            normalize_orcid(value)
    with pytest.raises(InvalidVocabularyInput):
        normalize_orcid(PID, environment="sandbox")


def test_public_token_profile_and_cache(client):
    client.get.return_value = response(
        {
            "orcid-identifier": {"path": PID.rsplit("/", 1)[-1]},
            "person": {
                "name": {"given-names": {"value": "Alex"}},
                "emails": ["private"],
            },
            "activities-summary": {
                "employments": {
                    "affiliation-group": [
                        {
                            "summaries": [
                                {
                                    "employment-summary": {
                                        "organization": {"name": "University"}
                                    }
                                }
                            ],
                        }
                    ]
                }
            },
        }
    )
    assert client.lookup("0000000218250097").as_dict() == {
        "id": PID,
        "label": "Alex",
        "affiliations": ["University"],
        "description": "University",
        "vocabulary": "ORCID",
    }
    assert client.search(PID)[0].id == PID
    assert client.get.call_count == 1
    assert (
        client.get.call_args.kwargs["headers"]["Authorization"] == "Bearer test-token"
    )
    assert client.get.call_args.kwargs["allow_redirects"] is False
    assert client.post.call_args.kwargs["data"]["grant_type"] == "client_credentials"
    assert client.post.call_args.kwargs["data"]["scope"] == "/read-public"


def test_search_and_missing_public_fields(client):
    client.get.return_value = response(
        {
            "expanded-result": [
                {
                    "orcid-id": PID.rsplit("/", 1)[-1],
                    "given-names": "Alex",
                    "family-names": "Taylor",
                    "institution-name": ["University", "University"],
                },
                {
                    "orcid-id": "0000-0002-1694-233X",
                    "given-names": "Alex",
                    "family-names": "Taylor",
                },
                {"orcid-id": "0000-0001-9971-0253"},
            ]
        }
    )
    choices = client.search("Alex Taylor", affiliation="University", limit=3)
    assert [choice.label for choice in choices] == ["Alex Taylor", "Alex Taylor", ""]
    assert choices[0].affiliations == ("University",)
    assert choices[1].affiliations == ()
    assert client.get.call_args.kwargs["params"]["q"] == (
        '(given-and-family-names:"Alex Taylor" OR credit-name:"Alex Taylor")'
        ' AND affiliation-org-name:"University"'
    )
    client.get.return_value = response({"expanded-result": None})
    assert client.search(affiliation='Example "Institute"') == ()
    assert r"\"Institute\"" in client.get.call_args.kwargs["params"]["q"]
    assert client.post.call_count == 1


def test_lookup_failure_states(client):
    client.get.side_effect = [
        response({}, 404),
        requests.Timeout(),
        response({}, 429, {"Retry-After": "30"}),
    ]
    for _ in range(2):
        with pytest.raises(VocabularyNotFound):
            client.lookup(PID)
    assert client.get.call_count == 1
    with pytest.raises(VocabularyProviderError):
        client.search("offline")
    for _ in range(2):
        with pytest.raises(VocabularyProviderError) as error:
            client.search("limited")
        assert error.value.status_code == 429
    assert client.get.call_count == 3


def test_unauthorized_api_response_evicts_token(client):
    client.get.side_effect = [
        response({}, 401),
        response({"expanded-result": []}),
    ]
    with pytest.raises(VocabularyProviderError):
        client.search("Alex")
    assert client.search("Alex") == ()
    assert client.post.call_count == 2


def test_missing_client_credentials():
    with pytest.raises(VocabularyProviderError, match="not configured"):
        OrcidProvider("", "")


def test_contributor_routes_return_public_profile_and_distinct_errors(
    client, monkeypatch
):
    from flask import Flask

    from ckanext.auscope_core.views import contributors

    monkeypatch.setitem(contributors.PROVIDERS, "orcid", lambda: client)
    app = Flask(__name__)
    app.register_blueprint(contributors.blueprint)
    browser = app.test_client()
    endpoint = "/api/auscope-core/v1/contributors/orcid"
    client.get.side_effect = [
        response({"expanded-result": []}),
        response({"orcid-identifier": {"path": PID.rsplit("/", 1)[-1]}}),
        response({}, 429),
    ]
    assert browser.get(endpoint, query_string={"affiliation": "University"}).json == {
        "items": []
    }
    item = browser.get(endpoint + "/lookup", query_string={"id": PID}).json["item"]
    assert item["id"] == PID and not item["label"]
    assert (
        browser.get(endpoint + "/lookup", query_string={"id": "invalid"}).status_code
        == 400
    )
    assert browser.get(endpoint, query_string={"q": "limited"}).status_code == 429
    assert browser.get(endpoint.replace("orcid", "unknown")).status_code == 404


def test_public_email_is_opt_in_and_credit_name_takes_precedence(client):
    client.get.return_value = response(
        {
            "orcid-identifier": {"path": PID.rsplit("/", 1)[-1]},
            "person": {
                "name": {
                    "credit-name": {"value": "Published Name"},
                    "given-names": {"value": "Given"},
                    "family-name": {"value": "Family"},
                },
                "emails": {
                    "email": [
                        {
                            "email": "private@example.test",
                            "visibility": "private",
                            "verified": True,
                        },
                        {
                            "email": "unverified@example.test",
                            "visibility": "public",
                            "verified": False,
                        },
                        {
                            "email": "public@example.test",
                            "visibility": "public",
                            "verified": True,
                        },
                        {
                            "email": "primary@example.test",
                            "visibility": "public",
                            "verified": True,
                            "primary": True,
                        },
                    ]
                },
            },
        }
    )
    item = client.lookup(PID)
    assert item.label == "Published Name"
    assert item.public_email == "primary@example.test"
    assert "email" not in item.as_dict()
    assert "example.test" not in repr(item)


def test_no_public_email_from_incomplete_or_limited_record(client):
    client.get.return_value = response(
        {
            "orcid-identifier": {"path": PID.rsplit("/", 1)[-1]},
            "person": {
                "emails": {
                    "email": [
                        {
                            "email": "limited@example.test",
                            "visibility": "limited",
                            "verified": True,
                        },
                        {"email": "unknown@example.test", "visibility": "public"},
                    ]
                }
            },
        }
    )
    item = client.lookup(PID)
    assert item.label == ""
    assert item.public_email is None
