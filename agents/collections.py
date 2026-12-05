"""Collections agent.

Finds unpaid invoices that are past due, most overdue first, then largest amount.
A matching payment stops the reminder. Small, recent debts get a reminder.
Large debts and debts older than 90 days go to the CFO.
"""

from datetime import date

from activity import log_action, send_to_owner
from config import AUTO_REMINDER_MAX_AMOUNT, AUTO_REMINDER_MAX_DAYS_OVERDUE, TODAY
from messages import already_paid_explanation, reminder_text

AGENT = "collections"
ALREADY_PAID = "marked unpaid but already paid"


def _money(value) -> float:
    return round(float(value), 2)


def _days_overdue(due_date: str) -> int:
    return (TODAY - date.fromisoformat(due_date)).days


def _matching_payment(invoice, payments) -> bool:
    invoice_amount = _money(invoice["amount"])
    return any(
        payment["invoice_id"] == invoice["invoice_id"] and _money(payment["amount"]) == invoice_amount
        for payment in payments
    )


def past_due_invoices(database) -> list[dict]:
    """Unpaid invoices whose due date is before the demo clock, ranked for chasing."""
    rows = []
    for invoice in database.invoices.find({"status": "unpaid"}):
        days = _days_overdue(invoice["due_date"])
        if days > 0:
            invoice["days_overdue"] = days
            rows.append(invoice)
    rows.sort(key=lambda invoice: (-invoice["days_overdue"], -_money(invoice["amount"])))
    return rows


def run(database) -> list[dict]:
    """Decide each past-due invoice and return the log rows written this run."""
    database.activity_log.delete_many({"agent": AGENT})
    database.owner_queue.delete_many({"agent": AGENT})

    payments = list(database.payments_received.find())
    written = []
    for invoice in past_due_invoices(database):
        amount = _money(invoice["amount"])
        days = invoice["days_overdue"]
        target_id = invoice["invoice_id"]

        if _matching_payment(invoice, payments):
            summary = already_paid_explanation(invoice)
            send_to_owner(
                database,
                agent=AGENT,
                target_id=target_id,
                amount=amount,
                reason=ALREADY_PAID,
                summary=summary,
            )
            written.append(
                log_action(
                    database,
                    agent=AGENT,
                    action="hold_already_paid",
                    target_id=target_id,
                    amount=amount,
                    reason=ALREADY_PAID,
                    outcome="owner",
                    message=summary,
                )
            )
            continue

        if days > AUTO_REMINDER_MAX_DAYS_OVERDUE:
            written.append(
                log_action(
                    database,
                    agent=AGENT,
                    action="escalate",
                    target_id=target_id,
                    amount=amount,
                    reason=(
                        f"{days} days overdue, which is more than "
                        f"{AUTO_REMINDER_MAX_DAYS_OVERDUE}, so Collections sent it to the CFO."
                    ),
                    outcome="escalated",
                )
            )
            continue

        if amount >= AUTO_REMINDER_MAX_AMOUNT:
            written.append(
                log_action(
                    database,
                    agent=AGENT,
                    action="escalate",
                    target_id=target_id,
                    amount=amount,
                    reason=(
                        f"${amount:,.2f} is ${AUTO_REMINDER_MAX_AMOUNT:,.0f} or more, "
                        "so Collections sent it to the CFO."
                    ),
                    outcome="escalated",
                )
            )
            continue

        message = reminder_text(invoice, days)
        written.append(
            log_action(
                database,
                agent=AGENT,
                action="send_reminder",
                target_id=target_id,
                amount=amount,
                reason=(
                    f"Under ${AUTO_REMINDER_MAX_AMOUNT:,.0f} and "
                    f"{days} days overdue, which is {AUTO_REMINDER_MAX_DAYS_OVERDUE} or less."
                ),
                outcome="auto",
                message=message,
            )
        )
    return written
