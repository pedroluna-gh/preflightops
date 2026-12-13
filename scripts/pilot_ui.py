"""Voluntary, single-operator Streamlit entry point for the local pilot."""

import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import streamlit as st
import yaml

from preflightops.assessment_binding import build_bound_assessment
from preflightops.bounded_input import validate_yaml_structure
from preflightops.first_assessment import assessment_context
from preflightops.risk_engine import assess_risk

_LABELS = {
    "needs_review": "Needed correction, clarification or escalation",
    "ready": "Ready for ordinary review",
    "unknown": "Insufficient evidence to judge",
}
_EVENTS = {
    "deploy": "Deployed now. Start the seven-day follow-up",
    "not-deployed": "Confirmed the change did not deploy",
    "lost": "Lost follow-up after deployment",
    "outcome": "Record the observed outcome after seven full days",
}
_PILOT_GUIDE = (
    "https://github.com/pedroluna-gh/preflightops/blob/main/"
    "docs/PILOT_RUNBOOK.md#registro-privado-por-cambio"
)
_MAX_BYTES = 1024 * 1024


def _database() -> Path | None:
    raw = os.environ.get("PREFLIGHTOPS_PILOT_DB", "")
    if (
        not raw
        or st.get_option("server.address") not in {"127.0.0.1", "::1"}
        or not st.get_option("server.enableXsrfProtection")
        or not st.get_option("server.enableCORS")
    ):
        return None
    candidate = Path(raw)
    if not candidate.is_absolute():
        return None
    from scripts.pilot_observation import RegisterError, local_path

    try:
        return local_path(candidate, private=True)
    except (OSError, RegisterError):
        return None


def _assessment(catalog: str, change: str, terraform: str, kubernetes: str):
    """Evaluate the first presentation offline and keep the full contract in memory only."""
    try:
        if any(len(raw.encode()) > _MAX_BYTES for raw in (catalog, change, terraform, kubernetes)):
            return None
        for raw in (catalog, change):
            validate_yaml_structure(raw)
        change_doc = yaml.safe_load(change)
        result = assess_risk(yaml.safe_load(catalog), change_doc, terraform, kubernetes)
        # Never reuse the private case key or a ticket ID as an assessment alias.
        alias = uuid4().hex
        return build_bound_assessment(
            result,
            change_doc=change_doc,
            change_id=alias,
            timestamp=datetime.now(UTC),
            context=assessment_context(alias, None),
        )
    except (
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        OverflowError,
        RecursionError,
        yaml.YAMLError,
    ):
        return None


def _open_case(database, recorder):
    st.subheader("Record a change")
    st.write(
        "Use the first presentation of your own change. You can run the assessment here "
        "or import the contract from that first run. The reviewer can judge the change privately."
    )
    st.caption(
        "Your personal register keeps categories, the technical signal, optional measurements, "
        "your judgment and follow-up. Inputs are processed in memory. Keep the private "
        "key to resume or withdraw. Agree on access and retention before enrolling."
    )
    if not st.checkbox(
        "I volunteer to record this real change privately and have prior consent "
        "from the people involved."
    ):
        return
    mode = st.radio(
        "First assessment",
        ["Evaluate my change here", "Import an Assessment Contract v1", "No assessment available"],
        key="pilot_input_mode",
    )
    with st.form("pilot_open"):
        catalog = change = terraform = kubernetes = ""
        upload = None
        if mode == "Evaluate my change here":
            st.caption(
                "Use an authorized change without secrets or personal data. The local contract "
                "includes a digest of the parsed change. The register keeps neither the contract "
                "nor its digests."
            )
            catalog = st.text_area("Service catalog (YAML)", max_chars=250_000)
            change = st.text_area("Change request (YAML)", max_chars=250_000)
            with st.expander("Optional Terraform and Kubernetes inputs"):
                terraform = st.text_area("Terraform plan", max_chars=250_000)
                kubernetes = st.text_area("Kubernetes manifest", max_chars=250_000)
        elif mode == "Import an Assessment Contract v1":
            upload = st.file_uploader(
                "First-run Assessment Contract v1 (JSON, up to 1 MiB)", type=["json"]
            )
        st.caption("Missing, invalid or oversized evidence records an unknown signal.")
        left, right = st.columns(2)
        with left:
            tier = st.selectbox("Impact tier", ["unknown", "tier-0", "tier-1", "tier-2", "tier-3"])
            partition = st.selectbox(
                "Preassigned group",
                ["calibration", "holdout"],
                help="Use the group agreed before the change outcome was known.",
            )
        with right:
            technology = st.selectbox(
                "Technology",
                ["unknown", "application", "terraform", "kubernetes", "mixed", "other"],
            )
            change_type = st.selectbox(
                "Change type",
                ["unknown", "deployment", "infrastructure", "configuration", "data", "other"],
            )
        with st.expander("Optional measurements at first presentation"):
            st.caption("Leave unmeasured values blank. Use zero only when verified.")
            measurements = {
                field: st.number_input(
                    prompt, min_value=0, max_value=limit, value=None, step=1, key=f"pilot_{field}"
                )
                for field, prompt, limit in (
                    ("pre_cab_minutes", "Preparation minutes, including waiting time", 525600),
                    ("rework_count", "Requests for correction before formal review", 100),
                    (
                        "evidence_completeness_pct",
                        "Applicable evidence verified (%, round down)",
                        100,
                    ),
                    ("manual_fields_avoided", "Verified manual entries avoided", 1000),
                )
            }
        submitted = st.form_submit_button("Open private case")
    if submitted:
        assessment = (
            _assessment(catalog, change, terraform, kubernetes) if catalog and change else None
        )
        if upload is not None and upload.size <= _MAX_BYTES:
            try:
                assessment = json.loads(upload.getvalue(), object_pairs_hook=recorder.unique_keys)
            except (ValueError, UnicodeError, RecursionError):
                assessment = None
        case_key = st.session_state.setdefault("pilot_pending_key", uuid4().hex)
        case = recorder.open_observation(
            database,
            consent_basis="obtained_before_collection",
            source="shadow",
            partition=partition,
            tier=tier,
            technology=technology,
            change_type=change_type,
            assessment=assessment,
            case=case_key,
            **measurements,
        )
        st.session_state["pilot_new_key"] = case
        st.session_state.pop("pilot_pending_key", None)
        st.rerun()


def _manage_case(database, recorder, new_key):
    st.subheader("Continue with your key")
    action = st.radio(
        "Case step",
        ["Blind human review", "Follow-up", "Withdraw my case"],
        key="pilot_step",
    )
    event = None
    indicators = []
    if action == "Follow-up":
        event = st.selectbox(
            "What happened?", list(_EVENTS), index=None, format_func=_EVENTS.__getitem__
        )
    with st.form("pilot_manage"):
        case = st.text_input(
            "Private case key", value=new_key or "", type="password", max_chars=128
        )
        if action == "Blind human review":
            st.write("Review the evidence available before the decision in your usual workspace.")
            label = st.selectbox(
                "My judgment", list(_LABELS), index=None, format_func=_LABELS.__getitem__
            )
            blind = st.checkbox(
                "I made this judgment before seeing the PreflightOps signal or the deployment outcome."
            )
            rating = st.selectbox(
                "How useful was the preparation for reviewing this change? (optional, 1–5)",
                [1, 2, 3, 4, 5],
                index=None,
                key="pilot_reviewer_rating",
            )
        elif action == "Follow-up" and event == "outcome":
            st.caption("Record all three observations for the same deployment.")
            indicators = [
                st.selectbox(prompt, ["Yes", "No"], index=None)
                for prompt in (
                    "Did the change fail?",
                    "Was there an unplanned rollback?",
                    "Was there an attributable incident?",
                )
            ]
        elif action == "Withdraw my case":
            confirm = st.checkbox("Permanently withdraw this case and erase its observation.")
        submit = st.form_submit_button("Save case update")
    if not submit:
        return
    if not case:
        st.warning("Enter the private key you received when you opened this case.")
        return
    if action == "Blind human review":
        if label is None or (not blind and label != "unknown"):
            st.warning("Confirm a blind judgment or choose insufficient evidence.")
            return
        recorder.label_observation(database, case, label, reviewer_rating=rating)
    elif action == "Follow-up":
        if event is None or (event == "outcome" and None in indicators):
            st.warning(
                "Choose an event and complete all three observations when recording the outcome."
            )
            return
        values = [value == "Yes" for value in indicators] if event == "outcome" else [None] * 3
        recorder.record_followup(
            database,
            case,
            event,
            change_failed=values[0],
            unplanned_rollback=values[1],
            change_incident=values[2],
        )
    else:
        if not confirm:
            st.warning("Confirm withdrawal to erase this observation.")
            return
        recorder.withdraw_observation(database, case)
        st.session_state.pop("pilot_new_key", None)
        st.session_state["pilot_withdrawn"] = True
        st.rerun()
    st.success("Case updated.")


def render_pilot():
    st.header("Voluntary shadow pilot")
    st.write(
        "Compare the technical assessment of your own change with your judgment and the "
        "observed outcome seven days after deployment. You keep control of the decision."
    )
    st.markdown(f"[Personal setup, privacy and pilot procedure]({_PILOT_GUIDE})")
    try:
        database = _database()
    except ModuleNotFoundError as exc:
        if exc.name != "jsonschema":
            raise
        st.info("Install the project's app and test extras to enable the local pilot validator.")
        return
    if database is None:
        st.info(
            "Open a personal instance to register your change. Set PREFLIGHTOPS_PILOT_DB "
            "to an absolute path in an existing private folder outside the project. "
            "Bind Streamlit to 127.0.0.1 and enable both CORS and XSRF protection."
        )
        return
    from scripts import pilot_observation as recorder

    if st.session_state.pop("pilot_withdrawn", False):
        st.success("Your case was withdrawn and its observation was erased from the register.")
    new_key = st.session_state.get("pilot_new_key")
    if new_key:
        st.success("Private case opened. Save this key to return or withdraw.")
        st.code(new_key, language=None)
        if st.button("Hide the key and leave this case"):
            st.session_state.pop("pilot_new_key", None)
            st.rerun()
    try:
        if (
            new_key
            or st.radio(
                "Access", ["Open my case", "I have a key"], horizontal=True, key="pilot_access"
            )
            == "I have a key"
        ):
            _manage_case(database, recorder, new_key)
        else:
            _open_case(database, recorder)
    except recorder.RegisterError as exc:
        st.error(str(exc))
    except (OSError, sqlite3.Error):
        st.error("The private register could not complete this operation.")
