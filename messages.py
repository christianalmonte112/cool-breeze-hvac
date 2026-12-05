"""Reminder text and owner-queue explanations.

The decision is already made by the rules. This file only writes the words.
If OPENAI_API_KEY is set, an LLM writes them. Otherwise a fixed template is used.
"""

import os

PAYMENT_LINK = "https://pay.coolbreeze.example/{invoice_id}"


def _money(amount) -> str:
    return f"${float(amount):,.2f}"


def _from_model(instruction: str, fallback: str) -> str:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        return fallback
    try:
        from openai import OpenAI

        reply = OpenAI(api_key=key).chat.completions.create(
            model="gpt-4o-mini",
            temperature=0.2,
            max_tokens=160,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You write one short, polite sentence for a small HVAC company. "
                        "Keep every dollar amount, date, invoice id, and link exactly as given."
                    ),
                },
                {"role": "user", "content": instruction},
            ],
        )
        text = (reply.choices[0].message.content or "").strip()
        return text or fallback
    except Exception:
        return fallback


def reminder_text(invoice, days_overdue: int) -> str:
    link = PAYMENT_LINK.format(invoice_id=invoice["invoice_id"])
    fallback = (
        f"Hello {invoice['customer']}, this is Cool Breeze HVAC. "
        f"Invoice {invoice['invoice_id']} for {_money(invoice['amount'])} was due on "
        f"{invoice['due_date']} and is {days_overdue} days past due. "
        f"Pay here: {link}"
    )
    instruction = (
        "Write a payment reminder that includes this payment link exactly:\n"
        f"{fallback}"
    )
    return _from_model(instruction, fallback)


def duplicate_bill_explanation(bill) -> str:
    fallback = (
        f"{bill['bill_id']} from {bill['vendor']} for {_money(bill['amount'])} "
        f"repeats vendor invoice {bill['vendor_invoice_number']}. "
        "Please confirm before anyone pays the copy."
    )
    return _from_model(
        "Write one friendly line for the owner about this duplicate bill:\n" + fallback,
        fallback,
    )


def new_vendor_explanation(bill) -> str:
    fallback = (
        f"{bill['vendor']} is not a regular vendor. {bill['bill_id']} for "
        f"{_money(bill['amount'])} is on hold until you approve the vendor."
    )
    return _from_model(
        "Write one friendly line for the owner about this new vendor bill:\n" + fallback,
        fallback,
    )


def too_old_explanation(invoice, days_overdue: int) -> str:
    fallback = (
        f"{invoice['customer']}'s invoice {invoice['invoice_id']} for {_money(invoice['amount'])} "
        f"is {days_overdue} days overdue, which is more than 90 days. "
        "Please decide whether to keep chasing it."
    )
    return _from_model(
        "Write one friendly line for the owner about this very old invoice:\n" + fallback,
        fallback,
    )


def over_limit_explanation(bill) -> str:
    fallback = (
        f"{bill['bill_id']} from {bill['vendor']} for {_money(bill['amount'])} "
        "is over the CFO's $2,500 limit. Please decide whether to pay it."
    )
    return _from_model(
        "Write one friendly line for the owner about this bill over the CFO limit:\n" + fallback,
        fallback,
    )


def defer_bill_explanation(bill, low_date: str, low_balance: float) -> str:
    fallback = (
        f"Paying {bill['bill_id']} for {_money(bill['amount'])} does not keep the cash "
        f"forecast at $5,000 or more. The lowest point is {_money(low_balance)} on {low_date}. "
        "Please decide whether to pay it."
    )
    return _from_model(
        "Write one friendly line for the owner about this deferred bill:\n" + fallback,
        fallback,
    )


def already_paid_explanation(invoice) -> str:
    fallback = (
        f"{invoice['customer']}'s invoice {invoice['invoice_id']} for "
        f"{_money(invoice['amount'])} is marked unpaid, but a matching payment "
        "is already on file. Please confirm before anyone sends a reminder."
    )
    return _from_model(
        "Write one friendly line for the owner about this already-paid invoice:\n" + fallback,
        fallback,
    )
