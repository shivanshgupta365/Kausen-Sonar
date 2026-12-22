"""Shared training hold. Importing this module never captures or trains data."""
from datetime import datetime
import math

HOLD_HOURS = 36
HOLD_SECONDS = HOLD_HOURS * 60 * 60
TRAINING_POLICY_CONTEXT = (
    "Kausen training rule: every source snapshot must complete a minimum 36-hour "
    "quarantine from its recorded capture time before training eligibility. "
    "Review and adjudication events must each complete the same hold. "
    "Expiry is not training authorization: current consent, rights, claim, privacy "
    "and lineage checks still apply. Never bypass or backdate the hold. "
    "Read AGENTS.md and docs/kausen/TRAINING_QUARANTINE_POLICY.md in the Kausen workspace. "
    "This notice does not enable collection or training."
)


def timestamp_epoch(value):
    if not isinstance(value, str):
        raise ValueError("capture/evidence timestamp is missing")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("capture/evidence timestamp must include a timezone")
    return parsed.timestamp()


def hold_elapsed(*timestamps, now):
    """Every input must age 36 hours; invalid timestamps fail closed."""
    try:
        return bool(timestamps) and math.isfinite(now) and all(
            now >= timestamp_epoch(value) + HOLD_SECONDS for value in timestamps
        )
    except (ValueError, TypeError, OverflowError):
        return False
