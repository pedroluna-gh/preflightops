"""Synthetic, offline SARIF producer contracts and adversarial input cases."""

import pytest

from preflightops.security_sarif import parse_sarif


def _run(name="CodeQL", **overrides):
    return {"tool": {"driver": {"name": name}}, "results": [], **overrides}


def _result(**overrides):
    return {"ruleId": "private-rule", "message": {"text": "private-message"}, **overrides}


def _report(*runs):
    return {"version": "2.1.0", "runs": list(runs)}


def _rule(score):
    return {
        "id": "private-rule",
        "defaultConfiguration": {"level": "warning"},
        "properties": {"security-severity": score},
    }


@pytest.mark.parametrize(
    "score, expected",
    [
        ("0.0", "UNKNOWN"),
        ("0.1", "LOW"),
        ("3.9", "LOW"),
        ("4", "MEDIUM"),
        ("6.9", "MEDIUM"),
        ("7.0", "HIGH"),
        ("8.9", "HIGH"),
        ("9", "CRITICAL"),
        ("10.0", "CRITICAL"),
    ],
)
def test_codeql_rule_metadata_precedes_diagnostic_level(score, expected):
    run = _run("CodeQL command-line toolchain", invocations=[{"executionSuccessful": True}])
    run["tool"]["driver"]["rules"] = [_rule(score)]
    run["results"] = [
        _result(ruleIndex=0),
        _result(),
        {"ruleIndex": 0, "message": {"id": "private-id"}},
    ]
    assert parse_sarif(_report(run), "codeql") == [expected] * 3


def _grouped_run(reference):
    run = _run(
        results=[_result(rule=reference, ruleIndex=0)],
        invocations=[
            {"executionSuccessful": True, "toolExecutionNotifications": [{"level": "note"}]}
        ],
    )
    run["tool"]["driver"]["rules"] = [_rule("1.0")]
    run["tool"]["extensions"] = [
        {"name": "first-pack", "rules": [_rule("5")]},
        {"name": "second-pack", "rules": [_rule("9.8")]},
    ]
    return run


def test_codeql_action_pack_indexes_are_scoped_to_the_selected_component():
    run = _grouped_run({"toolComponent": {"name": "second-pack", "index": 1}, "index": 0})
    run["results"].extend(
        [
            {
                "rule": {"toolComponent": {"index": 0}, "index": 0, "id": "private-rule"},
                "message": {"text": "private"},
            },
            _result(rule={"toolComponent": {"name": "second-pack"}}),
            _result(rule={"index": 0}),
        ]
    )
    assert parse_sarif(_report(run), "codeql") == ["CRITICAL", "MEDIUM", "CRITICAL", "LOW"]


@pytest.mark.parametrize(
    "reference",
    [
        {"index": 1},
        {"index": False},
        {"id": "conflict"},
        {"toolComponent": {"name": "absent"}},
        {"toolComponent": {"index": 2}},
        {"toolComponent": {"index": -1}},
        {"toolComponent": {"index": True}},
        {"toolComponent": {"index": 0, "name": "second-pack"}},
    ],
)
def test_ambiguous_extension_never_defaults_to_driver(reference):
    with pytest.raises(ValueError, match="invalid SARIF"):
        parse_sarif(_report(_grouped_run(reference)), "codeql")


def test_reject_duplicate_extension_names():
    run = _grouped_run({"toolComponent": {"name": "second-pack"}})
    run["tool"]["extensions"][0]["name"] = "second-pack"
    with pytest.raises(ValueError, match="invalid SARIF"):
        parse_sarif(_report(run), "codeql")


def test_trivy_keeps_the_higher_of_vendor_and_cvss_severity():
    run = _run("Trivy", results=[_result(level="error")])
    rule = _rule("7.2")
    run["tool"]["driver"]["rules"] = [rule]
    rule["properties"]["tags"] = ["private-title", "security", "CRITICAL"]
    assert parse_sarif(_report(run), "trivy") == ["CRITICAL"]
    rule["properties"]["tags"] = ["LOW"]
    assert parse_sarif(_report(run), "trivy") == ["HIGH"]


def test_gitleaks_result_with_no_level_and_private_data_is_still_critical():
    result = _result(
        locations=[{"physicalLocation": {"region": {"snippet": {"text": "private-snippet"}}}}],
        partialFingerprints={"author": "private-author"},
        suppressions=[{"kind": "inSource"}],
    )
    report = _report(_run("gitleaks", results=[result]))
    assert parse_sarif(report, "gitleaks") == ["CRITICAL"]
    assert parse_sarif(report, "sarif") == ["CRITICAL"]


def test_generic_mixed_tools_levels_and_explicit_clean_results():
    assert parse_sarif(_report(_run()), "codeql") == []
    run = _run("other", results=[_result(level=x) for x in ("error", "warning", "note", "none")])
    other = _run(results=[_result(), _result(properties={"security-severity": "9.1"})])
    other["tool"]["driver"]["rules"] = [
        {"id": "private-rule", "defaultConfiguration": {"level": "error"}}
    ]
    assert parse_sarif(_report(run, other), "sarif") == [
        "HIGH",
        "MEDIUM",
        "LOW",
        "UNKNOWN",
        "HIGH",
        "CRITICAL",
    ]


@pytest.mark.parametrize(
    "invocation",
    [
        {},
        {"executionSuccessful": False},
        {"executionSuccessful": 1},
        {"executionSuccessful": True, "exitCode": 1},
        {"executionSuccessful": True, "exitCode": False},
        {"executionSuccessful": True, "exitSignal": 1},
        {"executionSuccessful": True, "exitSignalName": "SIGTERM"},
        {"executionSuccessful": True, "exitSignalNumber": 15},
        {"executionSuccessful": True, "processStartFailureMessage": "private-detail"},
        {"executionSuccessful": True, "toolExecutionNotifications": [{"level": "error"}]},
        {"executionSuccessful": True, "toolConfigurationNotifications": [{"exception": {}}]},
    ],
)
def test_any_failed_invocation_invalidates_even_clean_reports(invocation):
    with pytest.raises(ValueError, match="invalid SARIF"):
        parse_sarif(_report(_run(), _run(invocations=[invocation])), "codeql")


@pytest.mark.parametrize(
    "report",
    [
        None,
        {},
        _report(),
        _report(None),
        {"version": "2.0.0", "runs": [_run()]},
        {**_report(_run()), "inlineExternalProperties": [{}]},
        _report(_run(externalPropertyFileReferences={"results": []})),
        _report(_run(), _run("CodeQL imitation")),
        _report(_run(" ")),
        _report({"tool": {"driver": {"name": "CodeQL"}}}),
        _report(_run(results=None)),
        _report(_run(results=[{}])),
        _report(_run(results=[_result(message={})])),
        _report(_run(results=[_result(level=["private-level"])])),
        _report(_run(results=[_result(level="private-level")])),
        _report(_run(results=[_result(kind="pass")])),
        _report(_run(results=[_result(rule={"index": 1})])),
        _report(_run(results=[_result(ruleIndex=False)])),
        _report(_run(results=[_result(ruleIndex=-1)])),
        _report(_run(results=[_result(ruleIndex=1)])),
    ],
)
def test_reject_ambiguous_or_incomplete_input_without_echoing_data(report):
    with pytest.raises(ValueError, match=r"^Incomplete or invalid SARIF evidence\.$"):
        parse_sarif(report, "codeql")


@pytest.mark.parametrize("score", [None, 8.9, True, "10.1", "-1", "inf", "NaN", "０.９", "1e1"])
def test_invalid_score_does_not_fall_back_to_a_warning(score):
    run = _run(results=[_result()])
    run["tool"]["driver"]["rules"] = [_rule(score)]
    with pytest.raises(ValueError, match="invalid SARIF"):
        parse_sarif(_report(run), "codeql")


@pytest.mark.parametrize("index", [None, 0])
def test_unknown_or_mismatched_rule_reference(index):
    run = _run(results=[_result(ruleId="other")])
    if index is not None:
        run["results"][0]["ruleIndex"] = index
    run["tool"]["driver"]["rules"] = [_rule("9.0")]
    with pytest.raises(ValueError, match="invalid SARIF"):
        parse_sarif(_report(run), "sarif")


def test_duplicate_rules_or_bad_trivy_metadata():
    run = _run("Trivy")
    run["tool"]["driver"]["rules"] = [_rule("1.0"), _rule("9.8")]
    with pytest.raises(ValueError, match="invalid SARIF"):
        parse_sarif(_report(run), "trivy")
    run["tool"]["driver"]["rules"] = [{"id": "test", "properties": {"tags": [{}]}}]
    with pytest.raises(ValueError, match="invalid SARIF"):
        parse_sarif(_report(run), "trivy")
