"""Record the owner's Approve or Decline choice and take it off the queue."""

from datetime import date

from activity import log_action
from agents.collections import ALREADY_PAID
from config import TODAY
from memory import remember_decision
from messages import reminder_text


def _money(value) -> float:
    return round(float(value), 2)


def decide(database, target_id: str, choice: str) -> None:
    item = database.owner_queue.find_one({"target_id": target_id})
    if item is None:
        return
    amount = _money(item.get("amount") or 0)
    if choice == "approve":
        _approve(database, item, amount)
    else:
        log_action(
            database,
            agent="owner",
            action="decline",
            target_id=target_id,
            amount=amount,
            reason="Owner declined.",
            outcome="owner",
        )
    database.owner_queue.delete_many({"target_id": target_id})
    remember_decision(database, item, choice)


def _approve(database, item, amount: float) -> None:
    target_id = item["target_id"]
    if target_id.startswith("BILL-"):
        database.bills.update_one({"bill_id": target_id}, {"$set": {"status": "paid"}})
        log_action(
            database,
            agent="owner",
            action="approve",
            target_id=target_id,
            amount=amount,
            reason="Owner approved the payment.",
            outcome="auto",
        )
        return

    if item.get("reason") == ALREADY_PAID:
        log_action(
            database,
            agent="owner",
            action="approve",
            target_id=target_id,
            amount=amount,
            reason="Owner confirmed the payment is already on file.",
            outcome="auto",
        )
        return

    invoice = database.invoices.find_one({"invoice_id": target_id})
    message = ""
    if invoice is not None:
        days = (TODAY - date.fromisoformat(invoice["due_date"])).days
        message = reminder_text(invoice, max(days, 0))
    log_action(
        database,
        agent="owner",
        action="approve",
        target_id=target_id,
        amount=amount,
        reason="Owner approved the reminder.",
        outcome="auto",
        message=message,
    )
