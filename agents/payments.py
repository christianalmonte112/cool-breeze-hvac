"""Payments agent.

Pays a bill on its own only when the vendor is regular, the amount is under
$500, and the bill is not a copy of another bill. A duplicate or a new vendor
goes to the owner. A regular vendor at $500 or more goes to the CFO.
"""

from activity import log_action, send_to_owner
from config import AUTO_PAY_MAX_AMOUNT
from messages import duplicate_bill_explanation, new_vendor_explanation

AGENT = "payments"
DUPLICATE = "held as a duplicate"
NEW_VENDOR = "new vendor"


def _money(value) -> float:
    return round(float(value), 2)


def _duplicate_key(bill) -> tuple:
    return (bill["vendor"], bill["vendor_invoice_number"], _money(bill["amount"]))


def run(database) -> list[dict]:
    """Decide every bill and return the log rows written this run.

    Bills are put back to unpaid first, so running the command again makes
    the same decisions instead of skipping bills already marked paid.
    """
    database.activity_log.delete_many({"agent": AGENT})
    database.owner_queue.delete_many({"agent": AGENT})
    database.bills.update_many({}, {"$set": {"status": "unpaid"}})

    regular = {
        vendor["vendor_name"]
        for vendor in database.vendors.find({"is_regular": True})
    }
    seen = set()
    written = []
    bills = sorted(database.bills.find(), key=lambda bill: bill["bill_id"])
    for bill in bills:
        amount = _money(bill["amount"])
        target_id = bill["bill_id"]
        key = _duplicate_key(bill)

        if key in seen:
            summary = duplicate_bill_explanation(bill)
            send_to_owner(
                database,
                agent=AGENT,
                target_id=target_id,
                amount=amount,
                reason=DUPLICATE,
                summary=summary,
            )
            written.append(
                log_action(
                    database,
                    agent=AGENT,
                    action="hold_duplicate",
                    target_id=target_id,
                    amount=amount,
                    reason=DUPLICATE,
                    outcome="owner",
                    message=summary,
                )
            )
            continue
        seen.add(key)

        if bill["vendor"] not in regular:
            summary = new_vendor_explanation(bill)
            send_to_owner(
                database,
                agent=AGENT,
                target_id=target_id,
                amount=amount,
                reason=NEW_VENDOR,
                summary=summary,
            )
            written.append(
                log_action(
                    database,
                    agent=AGENT,
                    action="hold_new_vendor",
                    target_id=target_id,
                    amount=amount,
                    reason=NEW_VENDOR,
                    outcome="owner",
                    message=summary,
                )
            )
            continue

        if amount >= AUTO_PAY_MAX_AMOUNT:
            written.append(
                log_action(
                    database,
                    agent=AGENT,
                    action="escalate",
                    target_id=target_id,
                    amount=amount,
                    reason=(
                        f"${amount:,.2f} is ${AUTO_PAY_MAX_AMOUNT:,.0f} or more, "
                        "so Payments sent it to the CFO."
                    ),
                    outcome="escalated",
                )
            )
            continue

        database.bills.update_one({"_id": bill["_id"]}, {"$set": {"status": "paid"}})
        written.append(
            log_action(
                database,
                agent=AGENT,
                action="pay_bill",
                target_id=target_id,
                amount=amount,
                reason=(
                    f"Regular vendor, under ${AUTO_PAY_MAX_AMOUNT:,.0f}, and not a duplicate."
                ),
                outcome="auto",
            )
        )
    return written
