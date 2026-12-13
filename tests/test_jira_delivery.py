"""Offline compatibility checks for opt-in Jira Cloud delivery."""

from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest

from preflightops import integrations
from preflightops.integration_errors import IntegrationError

ORIGIN = "https://example.atlassian.net"
ENV = {
    "JIRA_PROJECT_KEY": "OPS",
    "JIRA_EMAIL": "person@example.invalid",
    "JIRA_API_TOKEN": "synthetic",
}
CHANGE = {"change": {"id": "chg-42", "title": "Update checkout"}}
RESULT = {"service": "checkout", "risk_level": "HIGH"}
FIELDS = {"summary": "[HIGH] Update checkout (checkout)", "description": "Prepared for review"}


@pytest.fixture
def http(monkeypatch):
    transport = Mock()
    monkeypatch.setattr(integrations, "_http_request", transport)
    return transport


def push(*, origin=ORIGIN, expected=None, **env):
    return integrations.push_to_jira(
        origin,
        RESULT,
        CHANGE,
        ticket_markdown=FIELDS["description"],
        env={**ENV, **env},
        expected_key=expected,
    )


def test_unique_search_updates_only_changed_fields_and_converges_on_retry(http):
    issue = {"key": "OPS-17", "fields": {**FIELDS, "description": "Earlier text"}}
    http.side_effect = [
        (200, {"issues": [issue], "isLast": True}),
        (204, {}),
        (200, {"issues": [{**issue, "fields": FIELDS}], "isLast": True}),
    ]
    assert push(expected="OPS-17")["action"] == "updated"
    assert push(expected="OPS-17")["action"] == "unchanged"
    first, update, retry = http.call_args_list
    assert first == retry and first.args[1] == "GET"
    url = urlsplit(first.args[0])
    assert url.path == "/rest/api/2/search/jql"
    assert parse_qs(url.query) == {
        "jql": ['project = "OPS" AND labels = "preflightops-chg-42"'],
        "maxResults": ["2"],
        "fields": ["key,summary,description"],
    }
    assert update.args[:2] == (ORIGIN + "/rest/api/2/issue/OPS-17", "PUT")
    assert update.args[3] == {"fields": FIELDS}


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"issues": "missing"},
        {"issues": [{"key": "OPS-7"}, {"key": "OPS-8"}]},
        {"issues": [{"key": "OPS-7"}], "nextPageToken": "page-2"},
        {"issues": [], "nextPageToken": "page-2"},
        {"issues": [], "isLast": False},
        {"issues": [], "isLast": 1},
        {"issues": [None]},
        {"issues": [{}]},
        {"issues": [{"key": "OTHER-7"}]},
        {"issues": [{"key": "OPS-0"}]},
        {"issues": [{"key": "OPS-7/extra"}]},
        {"issues": [{"key": "OPS-7", "fields": []}]},
    ],
)
def test_ambiguous_incomplete_or_malformed_search_never_mutates(http, response):
    http.return_value = 200, response
    with pytest.raises(IntegrationError):
        push(JIRA_ALLOW_CREATE="true")
    assert http.call_count == 1 and http.call_args.args[1] == "GET"


@pytest.mark.parametrize("issues", [[], [{"key": "OPS-17"}]])
def test_explicit_target_requires_exact_match_even_with_create_permission(http, issues):
    http.return_value = 200, {"issues": issues, "isLast": True}
    with pytest.raises(IntegrationError):
        push(expected="OPS-18", JIRA_ALLOW_CREATE="true")
    assert http.call_count == 1 and http.call_args.args[1] == "GET"


@pytest.mark.parametrize("env", [{}, {"JIRA_ALLOW_CREATE": "false"}, {"JIRA_ALLOW_CREATE": "1"}])
def test_no_creation_without_explicit_consent(http, env):
    http.return_value = 200, {"issues": [], "isLast": True}
    with pytest.raises(IntegrationError, match="JIRA_ALLOW_CREATE"):
        push(**env)
    assert http.call_count == 1 and http.call_args.args[1] == "GET"


@pytest.mark.parametrize("reply", [{"key": "OPS-91"}, {}, {"key": "OTHER-91"}])
def test_opt_in_creation_never_retries_an_unconfirmed_write(http, reply):
    http.side_effect = [(200, {"issues": [], "isLast": True}), (201, reply)]
    if reply.get("key") == "OPS-91":
        assert push(JIRA_ALLOW_CREATE="true")["key"] == "OPS-91"
    else:
        with pytest.raises(IntegrationError, match="Reconcile"):
            push(JIRA_ALLOW_CREATE="true")
    assert [c.args[1] for c in http.call_args_list] == ["GET", "POST"]
    assert http.call_args.args[3]["fields"]["labels"] == ["preflightops", "preflightops-chg-42"]


@pytest.mark.parametrize(
    "params",
    [
        {"origin": "http://example.atlassian.net"},
        {"origin": ORIGIN + "/issue/OPS-1"},
        {"origin": "https://operator@example.atlassian.net"},
        {"JIRA_PROJECT_KEY": "OPS-1"},
        {"JIRA_PROJECT_KEY": "project with spaces"},
    ],
)
def test_invalid_origin_or_project_rejected_before_network(http, params):
    with pytest.raises(IntegrationError):
        push(**params)
    http.assert_not_called()
