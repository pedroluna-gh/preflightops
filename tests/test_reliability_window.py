import json
from datetime import date, timedelta

import pytest

from scripts import reliability_window as window

TODAY = date(2024, 3, 2)


def sample(*, valid=1_000, errors=1, blocked=0, invalid=0, source="field"):
    rows = [
        {"date": (TODAY - timedelta(days=i)).isoformat(), **dict.fromkeys(window.COUNTERS, 0)}
        for i in range(1, 31)
    ]
    rows[0].update(
        attempts=valid + invalid,
        operations_cli_completed=valid - errors - blocked,
        operations_cli_blocked=blocked,
        operations_cli_error=errors + invalid,
        invalid_input=invalid,
    )
    return {
        "schema_version": "reliability-window-v1",
        "source": source,
        "window_end": "2024-03-01",
        "days": rows,
    }


def test_expected_critical_is_a_completion_and_invalid_is_excluded():
    doc = sample(blocked=999, invalid=50)
    report = window.evaluate(doc, today=TODAY)
    assert report["status"] == "met"
    assert report["window_start"] == "2024-02-01"
    assert report["days_reported"] == 30
    assert report["completed"] == 0
    assert report["technical_completions"] == report["blocked"] == 999
    assert report["valid_attempts"] == 1000
    assert report["technical_errors"] == report["error_budget"] == 1
    assert report["completion_percent"] == 99.9
    doc["days"].reverse()
    assert window.evaluate(doc, today=TODAY) == report


@pytest.mark.parametrize(
    ("valid", "errors", "status", "percent"),
    [
        (0, 0, "insufficient", None),
        (999, 0, "insufficient", None),
        (1_000, 0, "met", 100.0),
        (1_000, 2, "missed", 99.8),
        (1_999, 2, "missed", 99.899),
        (2_000, 2, "met", 99.9),
        (2_000, 2_000, "missed", 0),
    ],
)
def test_exact_budget_and_minimum(valid, errors, status, percent):
    result = window.evaluate(sample(valid=valid, errors=errors, invalid=100), today=TODAY)
    assert result["status"] == status
    assert result["completion_percent"] == percent


@pytest.mark.parametrize("gap", ["middle", "start", "end", "unclassified", "empty"])
def test_no_rate_or_budget_for_unobserved_workload(gap):
    doc = sample(valid=2_000, errors=0)
    rows = doc["days"]
    if gap == "empty":
        rows.clear()
    elif gap == "unclassified":
        rows[-1]["attempts"] = 3
    else:
        del rows[{"middle": 14, "start": -1, "end": 0}[gap]]
    result = window.evaluate(doc, today=TODAY)
    assert result["status"] == "insufficient"
    assert result["completion_percent"] is result["error_budget"] is None
    assert result["unclassified_attempts"] == (3 if gap == "unclassified" else 0)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("date", "2024-01-31"),
        ("date", "2024-02-29"),
        ("date", "2024-02-30"),
        ("date", "20240301"),
        ("attempts", 999),
        ("attempts", window.MAX_COUNTER),
        ("attempts", 1000.0),
        ("operations_cli_blocked", True),
        ("operations_cli_error", -1),
        ("operations_cli_completed", "999"),
        ("invalid_input", 2),
        ("correlation_id", "sensitive"),
    ],
)
def test_invalid_daily_records(key, value):
    doc = sample()
    doc["days"][0][key] = value
    with pytest.raises(ValueError):
        window.evaluate(doc, today=TODAY)


@pytest.mark.parametrize(
    "update",
    [
        {"window_end": "2024-03-02"},
        {"window_end": "0001-01-01"},
        {"schema_version": "operations-v1"},
        {"source": "mixed"},
        {"assessment_id": "sensitive"},
        {"days": [None] * 31},
    ],
)
def test_requires_closed_bounded_window_and_no_identities(update):
    with pytest.raises(ValueError):
        window.evaluate(sample() | update, today=TODAY)


@pytest.mark.parametrize(
    ("doc", "code", "status"),
    [
        (sample(), 0, "met"),
        (sample(errors=2), 1, "missed"),
        (sample(valid=999), 1, "insufficient"),
        (sample(source="synthetic"), 1, "synthetic"),
    ],
)
def test_private_read_only_cli(tmp_path, capsys, doc, code, status):
    path = tmp_path / "private.json"
    payload = json.dumps(doc)
    path.write_text(payload)
    assert window.main([str(path)]) == code
    output = capsys.readouterr()
    assert json.loads(output.out)["status"] == status
    assert "private" not in output.out and not output.err
    assert path.read_text() == payload and list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize(
    "payload",
    [
        '{"source":"private",' + json.dumps(sample())[1:],
        json.dumps(sample() | {"private": "private"}),
        "[" * 10_000,
        " " * window.MAX_BYTES + "{}",
        "private",
    ],
    ids=["duplicate", "identity", "nested", "oversize", "invalid"],
)
def test_cli_rejects_invalid_documents_without_echo(tmp_path, capsys, payload):
    path = tmp_path / "private.json"
    path.write_text(payload)
    assert window.main([str(path)]) == 2
    output = capsys.readouterr()
    assert not output.out and "private" not in output.err and "Invalid" in output.err
