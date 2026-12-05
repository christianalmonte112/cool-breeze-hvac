"""CFO agent.

Runs Cash, then Collections, then Payments. Then it reviews what those agents
escalated. It may approve work up to $2,500 when nothing about it is suspicious.
A bill is approved only when paying it leaves every forecast day at $5,000 or more.
Anything over $2,500, more than 90 days overdue, or unsafe for cash goes to the owner.
"""

from datetime import date

from activity import log_action, send_to_owner
from agents.briefing import run as run_briefing
from agents.cash import build_forecast, lowest_day, run as run_cash
from agents.collections import run as run_collections
from agents.payments import run as run_payments
from config import (
    AUTO_REMINDER_MAX_DAYS_OVERDUE,
    CFO_APPROVAL_LIMIT,
    LOW_CASH_THRESHOLD,
    TODAY,
)
from messages import (
    defer_bill_explanation,
    over_limit_explanation,
    reminder_text,
    too_old_explanation,
)

AGENT = "cfo"
OVER_LIMIT = "over the CFO limit"
TOO_OLD = "more than 90 days overdue"
CASH_FLOOR = "paying would push the forecast below $5,000"


def _money(value) -> float:
    return round(float(value), 2)


def _days_overdue(due_date: str) -> int:
    return (TODAY - date.fromisoformat(due_date)).days


def _forecast_if_obligations_paid(database, skip_ids: set[str]) -> list[dict]:
    """Forecast with every bill counted except ones already held back from payment.

    Statuses are restored before this returns, so the decision does not wipe
    the payments the Payments agent just recorded.
    """
    originals = {
        bill["bill_id"]: bill["status"]
        for bill in database.bills.find({}, {"bill_id": 1, "status": 1})
    }
    try:
        for bill_id in originals:
            status = "paid" if bill_id in skip_ids else "unpaid"
            database.bills.update_one({"bill_id": bill_id}, {"$set": {"status": status}})
        return build_forecast(database)
    finally:
        for bill_id, status in originals.items():
            database.bills.update_one({"bill_id": bill_id}, {"$set": {"status": status}})


def _send_owner(database, *, target_id, amount, reason, summary) -> dict:
    send_to_owner(
        database,
        agent=AGENT,
        target_id=target_id,
        amount=amount,
        reason=reason,
        summary=summary,
    )
    return log_action(
        database,
        agent=AGENT,
        action="send_to_owner",
        target_id=target_id,
        amount=amount,
        reason=reason,
        outcome="owner",
        message=summary,
    )


def _review(database) -> None:
    held = {
        item["target_id"]
        for item in database.owner_queue.find({}, {"target_id": 1})
        if str(item["target_id"]).startswith("BILL-")
    }
    forecast = _forecast_if_obligations_paid(database, held)
    worst = lowest_day(forecast)
    floor_holds = worst is None

    escalations = list(
        database.activity_log.find({"outcome": "escalated", "action": "escalate"}).sort("timestamp", 1)
    )
    for item in escalations:
        target_id = item["target_id"]
        amount = _money(item["amount"])
        if target_id.startswith("INV-"):
            invoice = database.invoices.find_one({"invoice_id": target_id})
            days = _days_overdue(invoice["due_date"])
            if days > AUTO_REMINDER_MAX_DAYS_OVERDUE or amount > CFO_APPROVAL_LIMIT:
                if days > AUTO_REMINDER_MAX_DAYS_OVERDUE:
                    reason = TOO_OLD
                    summary = too_old_explanation(invoice, days)
                else:
                    reason = OVER_LIMIT
                    summary = (
                        f"{invoice['customer']}'s invoice {invoice['invoice_id']} for "
                        f"${amount:,.2f} is over the CFO's ${CFO_APPROVAL_LIMIT:,.0f} limit. "
                        "Please decide whether to keep chasing it."
                    )
                _send_owner(
                    database,
                    target_id=target_id,
                    amount=amount,
                    reason=reason,
                    summary=summary,
                )
                continue
            message = reminder_text(invoice, days)
            log_action(
                database,
                agent=AGENT,
                action="approve_reminder",
                target_id=target_id,
                amount=amount,
                reason=f"${amount:,.2f} is within the CFO's ${CFO_APPROVAL_LIMIT:,.0f} limit.",
                outcome="auto",
                message=message,
            )
            continue

        bill = database.bills.find_one({"bill_id": target_id})
        if amount > CFO_APPROVAL_LIMIT:
            _send_owner(
                database,
                target_id=target_id,
                amount=amount,
                reason=OVER_LIMIT,
                summary=over_limit_explanation(bill),
            )
            continue
        if not floor_holds:
            warning = database.activity_log.find_one(
                {"agent": "cash", "action": "low_cash_warning"},
                sort=[("_id", -1)],
            )
            if warning is not None and warning.get("amount") is not None:
                low_date = warning.get("target_id") or worst["date"].isoformat()
                low_balance = warning["amount"]
            else:
                low_date = worst["date"].isoformat()
                low_balance = worst["balance"]
            _send_owner(
                database,
                target_id=target_id,
                amount=amount,
                reason=CASH_FLOOR,
                summary=defer_bill_explanation(bill, low_date, low_balance),
            )
            continue
        database.bills.update_one({"bill_id": target_id}, {"$set": {"status": "paid"}})
        log_action(
            database,
            agent=AGENT,
            action="approve_payment",
            target_id=target_id,
            amount=amount,
            reason=(
                f"Within the CFO's ${CFO_APPROVAL_LIMIT:,.0f} limit, and paying it keeps "
                f"the forecast at ${LOW_CASH_THRESHOLD:,.0f} or more."
            ),
            outcome="auto",
        )


def run(database) -> dict:
    """Run the department and return the automatic-action and owner-queue counts."""
    database.activity_log.delete_many({"agent": AGENT})
    database.owner_queue.delete_many({"agent": AGENT})
    database.bills.update_many({}, {"$set": {"status": "unpaid"}})

    run_cash(database)
    run_collections(database)
    run_payments(database)
    _review(database)
    run_briefing(database)

    return {
        "auto": database.activity_log.count_documents({"outcome": "auto"}),
        "owner": database.owner_queue.count_documents({}),
    }
