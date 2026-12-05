"""Cash agent.

Builds a 30-day forecast from the starting balance in config.py.
Unpaid invoices that are not more than 90 days late are expected in:
on the due date if they are not yet due, or within 7 days if they are already late.
An invoice with a matching payment already on file is not incoming cash.
Bills leave on their due date. A balance under $5,000 on any day is logged
and sent to the CFO, with the date of the lowest balance.
"""

from datetime import date, timedelta

from activity import log_action
from config import (
    AUTO_REMINDER_MAX_DAYS_OVERDUE,
    FORECAST_DAYS,
    LOW_CASH_THRESHOLD,
    PAST_DUE_PAYMENT_LAG_DAYS,
    STARTING_CASH_BALANCE,
    TODAY,
)

AGENT = "cash"


def _money(value) -> float:
    return round(float(value), 2)


def _as_date(value: str) -> date:
    return date.fromisoformat(value)


def _already_collected(invoice, payments: list[dict]) -> bool:
    """True when payments_received has this invoice id and the same amount."""
    amount = _money(invoice["amount"])
    return any(
        payment.get("invoice_id") == invoice.get("invoice_id")
        and _money(payment.get("amount") or 0) == amount
        for payment in payments
    )


def build_forecast(database, *, include_every_bill: bool = False) -> list[dict]:
    """One row per day, today first. Balance is the cash left at the end of that day.

    include_every_bill reproduces the forecast Cash logs. Cash runs while every
    bill is still unpaid. Later agents mark some bills paid, and this flag keeps
    the chart on the forecast Cash already wrote down.
    """
    window_start = TODAY
    window_end = TODAY + timedelta(days=FORECAST_DAYS - 1)
    money_in = {window_start + timedelta(days=offset): 0.0 for offset in range(FORECAST_DAYS)}
    money_out = dict(money_in)
    payments = list(database.payments_received.find())

    for invoice in database.invoices.find({"status": "unpaid"}):
        if _already_collected(invoice, payments):
            continue
        due = _as_date(invoice["due_date"])
        late_days = (TODAY - due).days
        if late_days > AUTO_REMINDER_MAX_DAYS_OVERDUE:
            continue
        arrival = due if late_days <= 0 else TODAY + timedelta(days=PAST_DUE_PAYMENT_LAG_DAYS)
        if window_start <= arrival <= window_end:
            money_in[arrival] = _money(money_in[arrival] + _money(invoice["amount"]))

    bill_query = {} if include_every_bill else {"status": "unpaid"}
    for bill in database.bills.find(bill_query):
        due = _as_date(bill["due_date"])
        # A bill already due is treated as leaving today. Future bills leave on the due date.
        pay_on = TODAY if due < TODAY else due
        if window_start <= pay_on <= window_end:
            money_out[pay_on] = _money(money_out[pay_on] + _money(bill["amount"]))

    balance = _money(STARTING_CASH_BALANCE)
    days = []
    for offset in range(FORECAST_DAYS):
        day = TODAY + timedelta(days=offset)
        balance = _money(balance + money_in[day] - money_out[day])
        days.append(
            {
                "date": day,
                "money_in": money_in[day],
                "money_out": money_out[day],
                "balance": balance,
                "below_threshold": balance < LOW_CASH_THRESHOLD,
            }
        )
    return days


def lowest_day(forecast: list[dict]) -> dict | None:
    """The day the balance is lowest, if any day is under the cash floor."""
    low_days = [day for day in forecast if day["below_threshold"]]
    if not low_days:
        return None
    return min(low_days, key=lambda day: (day["balance"], day["date"]))


def run(database) -> dict | None:
    """Write the low-cash warning when the forecast breaks the floor. Return that log row."""
    database.activity_log.delete_many({"agent": AGENT})
    forecast = build_forecast(database, include_every_bill=True)
    worst = lowest_day(forecast)
    if worst is None:
        return None
    reason = (
        f"Balance is forecast to drop to ${worst['balance']:,.2f} on {worst['date'].isoformat()}, "
        f"which is below ${LOW_CASH_THRESHOLD:,.0f}. Cash told the CFO."
    )
    return log_action(
        database,
        agent=AGENT,
        action="low_cash_warning",
        target_id=worst["date"].isoformat(),
        amount=worst["balance"],
        reason=reason,
        outcome="escalated",
        message=reason,
    )
