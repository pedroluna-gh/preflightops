"""A production checkout canary must never borrow staging controls."""

import json
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from preflightops import cli
from preflightops.monitoring import validate_monitoring_evidence
from preflightops.risk_engine import assess_risk

ROOT = Path(__file__).resolve().parents[1]


def handoff():
    prod = yaml.safe_load((ROOT / "examples/services-high-risk.yaml").read_bytes())["services"][0]
    stage = dict(prod, environment="staging", criticality="low", tier="tier-3", owner="dev")
    stage["business_impact"] = "Synthetic traffic only"
    change = {
        "service": "checkout-api",
        "environment": "prod",
        "change_type": "deployment",
        "rollback_plan": "",
        "monitoring_plan": {"dashboards": ["checkout-latency"], "alerts": ["   "]},
        "validation_plan": [None],
    }
    return {"services": [stage, prod]}, {"change": change}


def correct(change):
    change.update(
        rollback_plan="If errors exceed 1% for 5 minutes, payments-team restores checkout-api:3.1.0.",
        monitoring_plan={"dashboards": ["checkout-latency"], "alerts": ["checkout-error-rate"]},
        validation_plan=["Run a synthetic checkout. Verify a single authorization per order."],
    )


@pytest.mark.parametrize("alias", ["prod", " PROD ", "Production", "production"])
def test_production_controls_are_order_independent(alias):
    services, doc = handoff()
    doc["change"]["environment"] = alias
    original = deepcopy((services, doc))
    report = assess_risk(services, doc)
    assert (services, doc) == original
    services["services"].reverse()
    assert report == assess_risk(services, doc)
    assert report["environment"] == "production"
    assert report["business_impact"] == services["services"][0]["business_impact"]
    assert report["missing_controls"] == ["rollback_plan", "monitoring_plan", "validation_plan"]
    assert report["risk_score"] == 100
    assert sum(f["score"] for f in report["triggered_rules"]) == 110
    assert report["risk_level"] == "CRITICAL"
    correct(doc["change"])
    fixed = assess_risk(services, doc)
    assert (fixed["risk_score"], fixed["risk_level"]) == (45, "MEDIUM")
    assert fixed["decision_record"]["automatic_approval"] is False


@pytest.mark.parametrize("env", [None, "unknown", "  ", "n/a", [], True, " staging ", "sandbox"])
def test_unknown_or_conflicting_environment_is_an_input_error(env):
    services, doc = handoff()
    doc["change"]["environment"] = env
    with pytest.raises(ValueError, match="environment"):
        assess_risk(services, doc)


@pytest.mark.parametrize("other", [{"environment": "PROD"}, {}, {"environment": None}])
def test_duplicate_and_unscoped_catalog_rows_never_win_by_position(other):
    services, doc = handoff()
    services["services"].append({"name": "checkout-api", **other})
    with pytest.raises(ValueError, match="environment"):
        assess_risk(services, doc)


@pytest.mark.parametrize("bad", [False, 0, [], None, "hihg", " "])
def test_invalid_criticality_cannot_remove_production_risk(bad):
    services, doc = handoff()
    correct(doc["change"])
    services["services"][1]["criticality"] = bad
    with pytest.raises(ValueError, match="criticality"):
        assess_risk(services, doc)


@pytest.mark.parametrize("field", ["environment", "service", "rollback_plan"])
def test_repeated_change_fields_cannot_replace_the_real_target(tmp_path, capsys, field):
    services, doc = handoff()
    correct(doc["change"])
    catalog = tmp_path / "catalog.yaml"
    change = tmp_path / "change.yaml"
    report = tmp_path / "report.md"
    catalog.write_text(yaml.safe_dump(services), encoding="utf-8")
    change.write_text(yaml.safe_dump(doc) + f"  {field}: private-canary-value\n", encoding="utf-8")
    args = ["--services", str(catalog), "--change", str(change), "--output", str(report)]
    assert cli.main(args) == 2
    error = capsys.readouterr().err
    assert "unique" in error and "private-canary-value" not in error
    assert not report.exists()


def test_alias_is_bound_to_the_production_monitor_only():
    _, doc = handoff()
    change = doc["change"]
    change["monitoring_plan"] = {"monitor_ids": ["errors"]}
    monitor = {"id": "errors", "enabled": True, "environment": "production", "provider": "grafana"}
    for env, count in [("production", 1), ("prod", 1), ("staging", 0), (None, 0)]:
        inventory = {"monitors": [dict(monitor, environment=env)]}
        _, result = validate_monitoring_evidence(change, inventory)
        assert result["enabled_monitor_count"] == count


def test_cli_handoff_and_ambiguous_target(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    services, doc = handoff()
    Path("services.yaml").write_text(yaml.safe_dump(services), encoding="utf-8")
    Path("change.yaml").write_text(yaml.safe_dump(doc), encoding="utf-8")
    args = ["--services", "services.yaml", "--change", "change.yaml", "--json-output"]
    assert cli.main([*args, "unsafe.json"]) == 1
    assert json.loads(Path("unsafe.json").read_bytes())["risk_score"] == 100
    correct(doc["change"])
    Path("change.yaml").write_text(yaml.safe_dump(doc), encoding="utf-8")
    assert cli.main([*args, "fixed.json"]) == 0
    assert json.loads(Path("fixed.json").read_bytes())["risk_score"] == 45
    services["services"].pop()
    Path("services.yaml").write_text(yaml.safe_dump(services), encoding="utf-8")
    assert cli.main([*args, "mismatch.json"]) == 2
    assert not Path("mismatch.json").exists()


def test_streamlit_drops_previous_result_when_environment_is_ambiguous():
    app_test = pytest.importorskip("streamlit.testing.v1").AppTest
    app = app_test.from_file(str(ROOT / "app.py"), default_timeout=45).run()
    services, doc = handoff()

    def run():
        app.text_area(key="services_input").set_value(yaml.safe_dump(services))
        app.text_area(key="change_input").set_value(yaml.safe_dump(doc))
        next(b for b in app.button if b.label == "Run Risk Assessment").click().run()
        assert not app.exception

    run()
    assert app.session_state["result"]["risk_score"] == 100
    correct(doc["change"])
    run()
    assert app.session_state["result"]["risk_score"] == 45
    services["services"].append(dict(services["services"][1]))
    run()
    assert "result" not in app.session_state
    assert any("Ambiguous service catalog" in error.value for error in app.error)
    services["services"].pop()
    run()
    assert app.session_state["result"]["risk_score"] == 45
    duplicate = yaml.safe_dump(doc) + "  environment: staging\n"
    app.text_area(key="change_input").set_value(duplicate)
    next(b for b in app.button if b.label == "Run Risk Assessment").click().run()
    assert not app.exception and "result" not in app.session_state
    assert any("unique" in e.value for e in app.error)
