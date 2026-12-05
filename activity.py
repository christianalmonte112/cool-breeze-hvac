"""Write one row to the activity log.

Every agent uses this so the log always has the same fields:
timestamp, agent, action, target_id, amount, reason, outcome.
outcome is one of "auto", "escalated", or "owner".
"""

from datetime import datetime, timezone


def log_action(database, *, agent, action, target_id, amount, reason, outcome, message=""):
    if outcome not in {"auto", "escalated", "owner"}:
        raise ValueError(f"outcome must be auto, escalated, or owner, not {outcome!r}")
    document = {
        "timestamp": datetime.now(timezone.utc),
        "agent": agent,
        "action": action,
        "target_id": target_id,
        "amount": round(float(amount), 2),
        "reason": reason,
        "outcome": outcome,
    }
    if message:
        document["message"] = message
    database.activity_log.insert_one(document)
    return document


def send_to_owner(database, *, agent, target_id, amount, reason, summary):
    """Park an item for the owner. The reason is the short flag the tests look for."""
    document = {
        "timestamp": datetime.now(timezone.utc),
        "agent": agent,
        "target_id": target_id,
        "amount": round(float(amount), 2),
        "reason": reason,
        "summary": summary,
    }
    database.owner_queue.insert_one(document)
    return document
