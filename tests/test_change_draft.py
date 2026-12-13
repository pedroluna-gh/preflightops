"""The offline draft is intentionally outside the assessment input contract."""

import json
import socket
from copy import deepcopy
from pathlib import Path

import jsonschema
import pytest
import yaml

from preflightops.risk_engine import assess_risk
from preflightops.sample_data import HIGH_RISK_SERVICES, LOW_RISK_CHANGE
from scripts.change_draft import build_draft, main

ROOT = Path(__file__).resolve().parents[1]


def test_draft_is_inert_until_an_operator_prepares_a_real_change():
    catalog = deepcopy(HIGH_RISK_SERVICES)
    draft = build_draft(catalog, "42", change_type="deployment")
    assert catalog == HIGH_RISK_SERVICES
    assert draft["missing_fields"] == ["rollback_plan", "monitoring_plan", "validation_plan"]
    assert draft["draft_change"]["id"] == "PR-42"
    with pytest.raises(ValueError, match="top-level"):
        assess_risk(catalog, draft)
    change = {"change": draft["draft_change"]}
    initial = assess_risk(catalog, change)
    assert set(draft["missing_fields"]) <= set(initial["missing_controls"])
    for key in draft["missing_fields"]:
        change["change"][key] = LOW_RISK_CHANGE["change"][key]
    schema = json.loads((ROOT / "schemas/change-request-v1.schema.json").read_text("utf-8"))
    jsonschema.validate(change, schema)
    result = assess_risk(catalog, change)
    assert result["missing_controls"] == []
    assert result["risk_score"] == 45
    assert result["decision_record"]["automatic_approval"] is False


def test_select_exactly_one_service_and_only_ask_for_missing_information():
    first = {"name": "api", "environment": "test", "rollback_required": False}
    second = {"name": "web", "environment": "prod"}
    catalog = {"services": [first, second]}
    with pytest.raises(ValueError):
        build_draft(catalog, "3")
    assert build_draft(catalog, "3", "api")["missing_fields"] == [
        "change_type",
        "monitoring_plan",
        "validation_plan",
    ]
    draft = build_draft(catalog, "3", "web", "network")
    assert draft["draft_change"]["environment"] is None
    assert "rollback_plan" in draft["missing_fields"]
    assert "change_type" not in draft["missing_fields"]


@pytest.mark.parametrize(
    "services",
    [
        [],
        ["api"],
        [{"name": "api"}, {"name": "api"}],
        [{"name": "unknown-service"}],
        [{"name": "api", "environment": ["production"]}],
    ],
)
def test_invalid_or_ambiguous_service_rejected(services):
    with pytest.raises(ValueError):
        build_draft({"services": services}, "3", "api")


def test_only_projected_metadata_leaves_the_catalog(tmp_path, monkeypatch, capsys):
    def offline(*args, **kwargs):
        raise AssertionError("Unexpected network access")

    monkeypatch.setattr(socket, "socket", offline)
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(tmp_path / "unread.json"))
    monkeypatch.setenv("GITHUB_TOKEN", "private-value")
    catalog = tmp_path / "catalog.yml"
    catalog.write_text(
        "services:\n- name: api\n  owner: private-value\n  description: private-value\n"
        "  rollback_plan: private-value\n  title: private-value\n  approval: true\n",
        encoding="utf-8",
    )
    output = tmp_path / "draft.yaml"
    args = ["--services", str(catalog), "--pr-number", "3", "--output", str(output)]
    assert main(args) == 0
    raw = output.read_text(encoding="utf-8")
    assert "private-value" not in raw and "approval" not in raw
    assert yaml.safe_load(raw)["draft_change"]["rollback_plan"] is None
    assert main(args) == 2
    assert output.read_text(encoding="utf-8") == raw
    logs = capsys.readouterr()
    assert "private-value" not in logs.out + logs.err


@pytest.mark.parametrize(
    "catalog,number",
    [
        ("services: [{name: private-value, name: api}]", "3"),
        ("services: [{name: 'api: private-value'}]", "3"),
        ("services: [&self {name: api, other: *self}]", "3"),
        ("services: [{name: api}]", "3\nprivate-value"),
        ("services: [{name: api}]", "0"),
        ("services: [{name: api}]", "9" * 500),
    ],
)
def test_invalid_input_never_echoed_or_written(catalog, number, tmp_path, capsys):
    source = tmp_path / "source.yaml"
    source.write_text(catalog, encoding="utf-8")
    output = tmp_path / "draft.yaml"
    assert main(["--services", str(source), "--pr-number", number, "--output", str(output)]) == 2
    assert not output.exists()
    logs = capsys.readouterr()
    assert "private-value" not in logs.out + logs.err
