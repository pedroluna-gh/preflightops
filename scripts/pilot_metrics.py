"""Local, aggregate-only measurements for a single sealed pilot cohort."""

from collections import Counter
from math import ceil, sqrt
from statistics import mean, median

MIN_CELL = 5
OUTCOMES = ("change_failed", "unplanned_rollback", "change_incident")


def _small(*counts: int) -> bool:
    """Zero is observable. Protect nonzero small cells and their complements together."""
    return any(0 < count < MIN_CELL for count in counts)


def _rate(count: int, total: int, *, wilson: bool = False) -> dict:
    rate = {
        "numerator": count,
        "denominator": total,
        "percent": 100 * count / total if total else None,
    }
    if wilson:
        upper = None
        if total:
            z = 1.645
            p = count / total
            upper = (
                p + z**2 / (2 * total) + z * sqrt(p * (1 - p) / total + z**2 / (4 * total**2))
            ) / (1 + z**2 / total)
        rate["wilson_upper_95_percent"] = 100 * upper if upper is not None else None
    return rate


def _accuracy(rows: list[dict], minutes: int | None) -> dict:
    cells = Counter((row["signal"], row["human_label"]) for row in rows)
    if _small(*cells.values()):
        return {"suppressed": True}
    tp, fp = cells["flagged", "needs_review"], cells["flagged", "ready"]
    tn, fn = cells["clear", "ready"], cells["clear", "needs_review"]
    pairs = tp + fp + tn + fn
    return {
        "matrix": {
            signal: {label: cells[signal, label] for label in ("needs_review", "ready", "unknown")}
            for signal in ("flagged", "clear", "unknown")
        },
        "unknown_signal": _rate(sum(r["signal"] == "unknown" for r in rows), len(rows)),
        "unknown_label": _rate(sum(r["human_label"] == "unknown" for r in rows), len(rows)),
        "conclusive_pairs": _rate(pairs, len(rows)),
        "ppv": _rate(tp, tp + fp),
        "fpr": _rate(fp, fp + tn, wilson=True),
        "fnr": _rate(fn, fn + tp, wilson=True),
        "false_alerts_per_100_conclusive": _rate(fp, pairs),
        "assumed_minutes_per_false_alert": minutes,
        "estimated_false_alert_minutes": fp * minutes if pairs and minutes is not None else None,
    }


def _followup(phases: Counter, rows: list[dict]) -> dict:
    if _small(*phases.values()):
        return {"suppressed": True}
    complete = phases["complete"]
    deployed = complete + phases["deploy"] + phases["lost"]
    # A rollback and an incident can coincide. Protect their intersections too.
    observations = [r["outcome"] for r in rows if r["outcome"] is not None]
    signatures = Counter(tuple(o[k] for k in OUTCOMES) for o in observations)
    return {
        "deployment_unconfirmed": phases["open"],
        "not_deployed": phases["not-deployed"],
        "pending": phases["deploy"],
        "lost": phases["lost"],
        "complete": complete,
        "deployed": deployed,
        "coverage": _rate(complete, deployed),
        "outcomes": (
            {"suppressed": True}
            if _small(*signatures.values())
            else {key: _rate(sum(o[key] for o in observations), complete) for key in OUTCOMES}
        ),
    }


def _measure(rows: list[dict], field: str) -> dict:
    values = [r[field] for r in rows if r[field] is not None]
    n = len(values)
    if _small(n, len(rows) - n):
        return {"suppressed": True}
    result: dict = {"measured": _rate(n, len(rows))}
    if not n:
        return result
    if field == "pre_cab_minutes":
        result.update(median=median(values), p95=sorted(values)[ceil(0.95 * n) - 1])
    elif field == "manual_fields_avoided":
        result.update(median=median(values), total=sum(values))
    else:
        threshold = {"rework_count": 1, "evidence_completeness_pct": 100, "reviewer_rating": 4}
        count = sum(v >= threshold[field] for v in values)
        if _small(count, n - count):
            return {"suppressed": True}
        if field == "rework_count":
            result.update(mean=mean(values), any_rework=_rate(count, n))
        elif field == "evidence_completeness_pct":
            result.update(complete=_rate(count, n), complete_of_recorded=_rate(count, len(rows)))
        else:
            result.update(median=median(values), rated_4_or_5=_rate(count, n))
    return result


def summarize(
    rows: list[dict], phases: Counter, *, cohort: str, basis: str, minutes: int | None
) -> dict:
    """Summarize validated records without publishing any private record attributes."""
    report: dict = {"cohort": cohort, "consent_basis": basis, "minimum_cell": MIN_CELL}
    if len(rows) < MIN_CELL:
        return {**report, "suppressed": True}
    fields = ["pre_cab_minutes", "rework_count", "evidence_completeness_pct", "reviewer_rating"]
    if cohort != "baseline":
        fields.append("manual_fields_avoided")
        report["accuracy"] = _accuracy(rows, minutes)
    report["recorded"] = len(rows)
    report["followup"] = _followup(phases, rows)
    report["measurements"] = {field: _measure(rows, field) for field in fields}
    return report
