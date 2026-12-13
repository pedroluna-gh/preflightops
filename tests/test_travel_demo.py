"""Rehearse the synthetic business checks and the real evidence boundary offline."""

import json
import socket

import pytest

from preflightops.governance_input import load_document
from scripts import travel_demo as demo


def _healthy():
    signals = load_document(demo.DATA / "signals.yaml")
    signals["regions"]["south"]["p95_ms"] = 250
    signals["booking"]["confirmed"] = 10
    signals["rings"][1]["minutes"] = 15
    return signals


def test_offline_demo_replays_without_using_machine_identity(monkeypatch, capsys):
    def offline(*args, **kwargs):
        raise AssertionError("Network access forbidden")

    monkeypatch.setattr(socket, "socket", offline)
    monkeypatch.setenv("GITHUB_REPOSITORY", "private-repo")
    monkeypatch.setenv("PREFLIGHTOPS_EVIDENCE_PRIVATE_KEY", "unused-machine-key")
    assert demo.main() == 0
    raw = capsys.readouterr().out
    assert "private-repo" not in raw and "unused-machine-key" not in raw
    assert demo.main() == 0
    assert raw == capsys.readouterr().out
    result = json.loads(raw)
    assert result["synthetic"] and not result["grants_approval"]
    assert result["missing_plan_exit"] == 2
    assert result["out_of_scope_monitor"] == "fail"
    assert result["out_of_scope_risk"] == 80
    assert result["booking_monitors"] == "pass"
    assert result["technical_risk"] == {"level": "MEDIUM", "value": 55}
    assert result["api_ok"] and result["evidence"] == "verified"
    assert result["business_review"] == {
        "regions_to_hold": ["south"],
        "booking": "HOLD_FOR_HUMAN_RECONCILIATION",
        "rings": "HOLD_EXPANSION",
        "expansion": "HOLD",
    }


@pytest.mark.parametrize("count", [None, 0, 9, 11, True, "10"])
def test_api_success_cannot_replace_booking_confirmation(count):
    signals = _healthy()
    signals["booking"]["confirmed"] = count
    advice = demo.business_review(signals)
    assert advice["booking"] == "HOLD_FOR_HUMAN_RECONCILIATION"
    assert advice["expansion"] == "HOLD"


@pytest.mark.parametrize("field", ["minutes", "health", "owner", "recovery"])
def test_every_ring_needs_all_four_controls(field):
    signals = _healthy()
    assert demo.business_review(signals)["expansion"] == "OWNER_REVIEW"
    del signals["rings"][0][field]
    assert demo.business_review(signals)["expansion"] == "HOLD"


def test_one_region_cannot_mask_another():
    signals = _healthy()
    signals["regions"]["north"]["availability_bps"] = 9989
    advice = demo.business_review(signals)
    assert advice["regions_to_hold"] == ["north"]
    assert advice["expansion"] == "HOLD"


@pytest.mark.parametrize("name", ["demo-signals", "demo-business-review", "assessment-contract"])
def test_modified_inputs_stop_the_rehearsal(monkeypatch, capsys, name):
    verify = demo.verify_evidence_v2

    def tamper(*args, **kwargs):
        kwargs["expected_inputs"][name] = b"replaced"
        return verify(*args, **kwargs)

    monkeypatch.setattr(demo, "verify_evidence_v2", tamper)
    assert demo.main() == 2
    logs = capsys.readouterr()
    assert logs.out == ""
    assert "Hold expansion" in logs.err
