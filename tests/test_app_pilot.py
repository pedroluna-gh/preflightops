"""Exercise the private pilot with fabricated changes and an isolated local database."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from preflightops import sample_data
from scripts import pilot_observation

streamlit = pytest.importorskip("streamlit")
AppTest = pytest.importorskip("streamlit.testing.v1").AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


def open_pilot():
    ui = AppTest.from_file(str(APP), default_timeout=30).run()
    ui.radio(key="preflight_page").set_value("Voluntary pilot").run()
    assert not ui.exception
    return ui


def button(ui, label):
    return next(item for item in ui.button if item.label == label)


@pytest.fixture
def private_database(monkeypatch, tmp_path):
    private_dir = tmp_path.resolve() / "personal-register"
    private_dir.mkdir(mode=0o700)
    db = private_dir / "pilot.sqlite"
    monkeypatch.setenv("PREFLIGHTOPS_PILOT_DB", str(db))
    original_get_option = streamlit.get_option
    monkeypatch.setattr(
        streamlit,
        "get_option",
        lambda key: {
            "server.address": "127.0.0.1",
            "server.enableCORS": True,
            "server.enableXsrfProtection": True,
        }.get(key, original_get_option(key)),
    )
    return db


@pytest.mark.parametrize(
    "misconfigured",
    [
        "missing",
        "relative",
        "repository",
        "shared-server",
        "server.enableCORS",
        "server.enableXsrfProtection",
    ],
)
def test_pilot_invitation_creates_nothing_when_unavailable(
    monkeypatch, private_database, misconfigured
):
    if misconfigured == "missing":
        monkeypatch.delenv("PREFLIGHTOPS_PILOT_DB")
    elif misconfigured == "relative":
        monkeypatch.setenv("PREFLIGHTOPS_PILOT_DB", "local.sqlite")
    elif misconfigured == "repository":
        monkeypatch.setenv("PREFLIGHTOPS_PILOT_DB", str(APP.parent / "local.sqlite"))
    else:
        original_get_option = streamlit.get_option
        disabled = (
            {"server.address": "0.0.0.0"}
            if misconfigured == "shared-server"
            else {misconfigured: False}
        )
        monkeypatch.setattr(
            streamlit,
            "get_option",
            lambda key: disabled.get(key, original_get_option(key)),
        )
    ui = open_pilot()
    assert ui.info and not ui.button and not ui.text_input
    assert not private_database.exists()
    ui.radio(key="preflight_page").set_value("Risk assessment").run()
    button(ui, "Run Risk Assessment").click().run()
    assert not ui.exception and any(metric.label == "Risk Score" for metric in ui.metric)


def test_first_change_remains_blind_and_can_be_resumed_and_withdrawn(monkeypatch, private_database):
    # Keep even this temporary fixture out of ordinary exports.
    real_open = pilot_observation.open_observation

    def open_fixture(database, **fields):
        assert fields["consent_basis"] == "obtained_before_collection"
        return real_open(database, **{**fields, "consent_basis": "synthetic_fixture"})

    monkeypatch.setattr(pilot_observation, "open_observation", open_fixture)
    ui = open_pilot()
    assert not ui.text_area and not ui.button and not private_database.exists()
    ui.checkbox[0].check().run()
    assert all(editor.value == "" for editor in ui.text_area)
    ui.text_area[0].set_value(yaml.safe_dump(sample_data.CRITICAL_RISK_SERVICES))
    ui.text_area[1].set_value(yaml.safe_dump(sample_data.CRITICAL_RISK_CHANGE))
    ui.text_area[2].set_value(sample_data.CRITICAL_TERRAFORM_TEXT)
    ui.text_area[3].set_value(sample_data.RISKY_K8S_TEXT)
    button(ui, "Open private case").click().run()
    assert not ui.exception and not ui.metric and len(ui.code) == 1
    key = ui.code[0].value
    with closing(sqlite3.connect(private_database)) as db:
        row = db.execute("SELECT admission,action,human_label FROM cases").fetchone()
        assert json.loads(row[0])["signal"] == "flagged" and row[1:] == ("BLOCK", None)
    visible_text = "\n".join(
        item.value
        for kind in ("markdown", "caption", "info", "success", "warning", "error")
        for item in ui.get(kind)
    )
    assert all(value not in visible_text for value in ("BLOCK", "CRITICAL", "flagged"))
    # Resume in a new browser session using only the bearer key.
    ui = open_pilot()
    ui.radio(key="pilot_access").set_value("I have a key").run()
    assert not ui.metric and not ui.code
    ui.text_input[0].set_value(key)
    ui.selectbox[0].set_value("ready")
    button(ui, "Save case update").click().run()
    assert ui.warning
    ui.checkbox[0].check()
    button(ui, "Save case update").click().run()
    assert not ui.exception and ui.success
    with closing(sqlite3.connect(private_database)) as db:
        assert db.execute("SELECT human_label FROM cases").fetchone()[0] == "ready"
    ui.radio(key="pilot_step").set_value("Follow-up").run()
    ui.selectbox[0].set_value("deploy").run()
    ui.text_input[0].set_value(key)
    button(ui, "Save case update").click().run()
    assert not ui.exception and ui.success
    ui.selectbox[0].set_value("outcome").run()
    for field in ui.selectbox[1:]:
        field.set_value("No")
    button(ui, "Save case update").click().run()
    assert not ui.exception and ui.error
    ui.radio(key="pilot_step").set_value("Withdraw my case").run()
    ui.text_input[0].set_value(key)
    ui.checkbox[0].check()
    button(ui, "Save case update").click().run()
    assert not ui.exception and ui.success
    with closing(sqlite3.connect(private_database)) as db:
        assert db.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == 0


@pytest.mark.parametrize("source", ["valid", "duplicate-keys", "oversized", "absent"])
def test_import_and_retries_without_disclosing_or_replacing_the_signal(
    monkeypatch, private_database, source
):
    from scripts.pilot_ui import _assessment

    contract = _assessment(
        yaml.safe_dump(sample_data.CRITICAL_RISK_SERVICES),
        yaml.safe_dump(sample_data.CRITICAL_RISK_CHANGE),
        sample_data.CRITICAL_TERRAFORM_TEXT,
        sample_data.RISKY_K8S_TEXT,
    )
    contents = json.dumps(contract).encode()
    if source == "duplicate-keys":
        contents = b'{"schema_version":"duplicate",' + contents[1:]
    size = len(contents) if source != "oversized" else 1024 * 1024 + 1

    def read_upload():
        assert source != "oversized"
        return contents

    monkeypatch.setattr(
        streamlit,
        "file_uploader",
        lambda *a, **kw: SimpleNamespace(size=size, getvalue=read_upload),
    )
    keys = []
    real_open = pilot_observation.open_observation

    def retry_after_commit(database, **fields):
        keys.append(fields["case"])
        result = real_open(database, **{**fields, "consent_basis": "synthetic_fixture"})
        if len(keys) == 1:
            raise pilot_observation.RegisterError("Local register operation failed.")
        return result

    monkeypatch.setattr(pilot_observation, "open_observation", retry_after_commit)
    ui = open_pilot()
    ui.checkbox[0].check().run()
    mode = "No assessment available" if source == "absent" else "Import an Assessment Contract v1"
    ui.radio(key="pilot_input_mode").set_value(mode).run()
    button(ui, "Open private case").click().run()
    assert not ui.exception and ui.error
    button(ui, "Open private case").click().run()
    assert not ui.exception and len(ui.code) == 1 and keys[0] == keys[1] == ui.code[0].value
    with closing(sqlite3.connect(private_database)) as db:
        rows = db.execute("SELECT admission FROM cases").fetchall()
    assert len(rows) == 1
    assert json.loads(rows[0][0])["signal"] == ("flagged" if source == "valid" else "unknown")


def test_assessment_projection_ignores_unrelated_private_text():
    from preflightops.assessment_binding import verify_assessment_binding
    from preflightops.first_assessment import assessment_context
    from preflightops.risk_engine import assess_risk
    from scripts.pilot_ui import _assessment

    services = yaml.safe_dump(sample_data.LOW_RISK_SERVICES)
    change = yaml.safe_dump(sample_data.LOW_RISK_CHANGE)
    first = _assessment(services, change, "", "")
    other = _assessment(services + "\n# Private note unique to this presentation", change, "", "")
    assert first["inputs"] == other["inputs"]
    assert {item["name"] for item in first["inputs"]} == {"risk-report-v1", "change"}
    alias = first["change_id"]
    assert alias != other["change_id"] and alias != sample_data.LOW_RISK_CHANGE["change"]["id"]
    context = assessment_context(alias, None)
    assert first["context"] == context.to_dict()
    verify_assessment_binding(
        first,
        assess_risk(sample_data.LOW_RISK_SERVICES, sample_data.LOW_RISK_CHANGE),
        change_doc=sample_data.LOW_RISK_CHANGE,
        change_id=alias,
        context=context,
    )


def test_private_change_digest_stays_in_memory_and_does_not_leak_notes(private_database):
    from scripts.pilot_ui import _assessment

    services = yaml.safe_dump(sample_data.LOW_RISK_SERVICES)
    change = yaml.safe_dump(sample_data.LOW_RISK_CHANGE)
    contract = _assessment(services, change + "  note: private-synthetic-note\n", "", "")
    assert contract and "private-synthetic-note" not in json.dumps(contract)
    key = pilot_observation.open_observation(
        private_database,
        assessment=contract,
        consent_basis="synthetic_fixture",
        source="shadow",
        partition="calibration",
        tier="tier-3",
        technology="application",
        change_type="deployment",
    )
    assert key != contract["change_id"]
    register = private_database.read_bytes()
    for value in (
        "private-synthetic-note",
        contract["change_id"],
        contract["assessment_id"],
        *(item["hash"]["value"] for item in contract["inputs"]),
    ):
        assert value.encode() not in register
    with closing(sqlite3.connect(private_database)) as db:
        assert db.execute("SELECT action,human_label FROM cases").fetchone() == ("PROCEED", None)
