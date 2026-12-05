"""Run the Cash agent by itself and print the 30-day forecast.

From the codes folder, after seed.py has loaded the demo data:

    python run_cash.py
"""

import sys

from pymongo.errors import PyMongoError

from agents.cash import build_forecast, run
from config import LOW_CASH_THRESHOLD, STARTING_CASH_BALANCE
from db import connect, hide_secrets


def _print_forecast(forecast) -> None:
    print(f"Starting cash: ${STARTING_CASH_BALANCE:,.2f}")
    print(f"{'date':<12} {'in':>10} {'out':>10} {'balance':>12}")
    for day in forecast:
        flag = "  LOW" if day["below_threshold"] else ""
        print(
            f"{day['date'].isoformat():<12} {day['money_in']:>10,.2f} "
            f"{day['money_out']:>10,.2f} {day['balance']:>12,.2f}{flag}"
        )


def main() -> int:
    client = None
    try:
        client, database = connect()
        forecast = build_forecast(database)
        warning = run(database)
    except PyMongoError as exc:
        print("Could not connect. Start local MongoDB and check MONGODB_URI in .env.")
        print(hide_secrets(str(exc)))
        return 1
    finally:
        if client is not None:
            client.close()

    _print_forecast(forecast)
    if warning is None:
        print(f"No day drops below ${LOW_CASH_THRESHOLD:,.0f}.")
        return 0
    print(
        f"Low-cash warning: ${warning['amount']:,.2f} on {warning['target_id']}. "
        "Escalated to the CFO."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
