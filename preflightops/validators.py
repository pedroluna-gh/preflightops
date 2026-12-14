"""Validators for rollback plans, monitoring plans, and validation plans."""

# Vague phrases that signal a rollback plan is not actually a plan.
VAGUE_ROLLBACK_PHRASES = [
    "rollback if needed",
    "if needed",
    "n/a",
    "none",
    "todo",
    "revert",
    "we will rollback",
]

# Minimum number of characters a rollback plan must have to be considered real.
MIN_ROLLBACK_LENGTH = 25


def is_bad_rollback_plan(text) -> bool:
    """Return True when a rollback plan is missing, too short, or only vague.

    A good rollback plan should ideally mention an action, a trigger, an owner,
    the previous version, estimated time, or validation. For the MVP we only
    validate length and the presence of obviously vague phrases.
    """
    if not isinstance(text, str):
        return True

    cleaned = text.strip()

    # Empty
    if not cleaned:
        return True

    # Too short to contain a real plan
    if len(cleaned) < MIN_ROLLBACK_LENGTH:
        return True

    # The whole plan is just a vague phrase
    lowered = cleaned.lower()
    if lowered in VAGUE_ROLLBACK_PHRASES:
        return True

    return False


def canonical_environment(value: object) -> str:
    """Reserve production aliases while preserving custom environment identifiers."""
    if not isinstance(value, str) or value.strip().lower() in {
        "",
        "unknown",
        "not-provided",
        "n/a",
        "none",
        "null",
        "tbd",
    }:
        raise ValueError("Specify a valid target environment for this change and catalog entry.")
    if value.strip().lower() in {"prod", "production"}:
        return "production"
    if value != value.strip():
        raise ValueError("Remove surrounding whitespace from the environment name.")
    return value


def _has_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _non_empty(value) -> bool:
    """A field needs actual text. A list of blank placeholders provides no evidence."""
    if isinstance(value, list):
        return any(_has_text(item) for item in value)
    return _has_text(value)


def is_monitoring_plan_incomplete(monitoring_plan) -> bool:
    """Return True when the monitoring plan is missing or incomplete.

    A complete monitoring plan should include at least two of:
    dashboards, alerts, validation_window, success_criteria, logs.
    """
    if not isinstance(monitoring_plan, dict):
        return True

    keys = ["dashboards", "alerts", "validation_window", "success_criteria", "logs"]
    present = sum(1 for key in keys if _non_empty(monitoring_plan.get(key)))

    return present < 2


def is_validation_plan_valid(validation_plan) -> bool:
    """Require at least one textual validation step."""
    return isinstance(validation_plan, list) and _non_empty(validation_plan)
