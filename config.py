"""Dollar limits and the demo clock for Cool Breeze HVAC finance agents.

Every agent reads its limits from this file. Change a number here and the
next run follows the new rule. Do not put secrets in this file.
"""

from datetime import date

# Fixed clock so every demo run makes the same decisions.
TODAY = date(2026, 12, 5)

# MongoDB database name. The connection string itself lives in .env.
DATABASE_NAME = "cool_breeze"

# Cash on hand at the start of the forecast. The cash agent reads this.
STARTING_CASH_BALANCE = 8000.00

# Collections
# Send a reminder on its own only when the invoice is UNDER this amount
# AND it is not more than AUTO_REMINDER_MAX_DAYS_OVERDUE days past due.
# $1,000 or more goes to the CFO. More than 90 days goes to the owner.
AUTO_REMINDER_MAX_AMOUNT = 1000.00
AUTO_REMINDER_MAX_DAYS_OVERDUE = 90

# Cash forecast
FORECAST_DAYS = 30
# Warn the CFO if the balance is forecast to drop BELOW this on any day.
LOW_CASH_THRESHOLD = 5000.00
# An unpaid invoice already past due is assumed to arrive within this many days.
# An unpaid invoice that is not yet due is assumed to arrive on its due date.
# Invoices more than AUTO_REMINDER_MAX_DAYS_OVERDUE days late are left out.
PAST_DUE_PAYMENT_LAG_DAYS = 7

# Payments
# Pay a bill on its own only when the vendor is regular, the bill is not a
# duplicate, AND the amount is UNDER this number. $500 or more goes to the CFO.
AUTO_PAY_MAX_AMOUNT = 500.00

# CFO
# The CFO may approve an escalation at or under this amount when nothing
# about it is suspicious (not a duplicate, not an unknown vendor, not
# already paid, not more than 90 days overdue).
CFO_APPROVAL_LIMIT = 2500.00
# A bill is approved only if paying it keeps every forecast day at or above
# this balance. Otherwise the CFO defers it to the owner.
CFO_MIN_CASH_AFTER_PAYMENT = 5000.00
