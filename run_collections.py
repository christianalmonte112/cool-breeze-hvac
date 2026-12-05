"""Run the Collections agent by itself and print the activity log.

From the codes folder, after seed.py has loaded the demo data:

    python run_collections.py
"""

import sys
from datetime import timezone
from zoneinfo import ZoneInfo

from pymongo.errors import PyMongoError

from agents.collections import run
from db import connect, hide_secrets

EASTERN = ZoneInfo("America/New_York")


def _print_log(rows) -> None:
    print(f"{'time (ET)':<23} {'agent':<12} {'action':<18} {'item':<10} {'amount':>10}  outcome  reason")
    for row in rows:
        stamp = row["timestamp"]
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        stamp = stamp.astimezone(EASTERN).strftime("%Y-%m-%d %H:%M:%S ET")
        print(
            f"{stamp:<23} {row['agent']:<12} {row['action']:<18} {row['target_id']:<10} "
            f"{row['amount']:>10,.2f}  {row['outcome']:<7}  {row['reason']}"
        )
        if row.get("message"):
            print(f"  message: {row['message']}")


def main() -> int:
    client = None
    try:
        client, database = connect()
        rows = run(database)
    except PyMongoError as exc:
        print("Could not connect. Start local MongoDB and check MONGODB_URI in .env.")
        print(hide_secrets(str(exc)))
        return 1
    finally:
        if client is not None:
            client.close()

    print(f"Collections wrote {len(rows)} log rows.")
    _print_log(rows)
    counts = {"auto": 0, "escalated": 0, "owner": 0}
    for row in rows:
        counts[row["outcome"]] += 1
    print(
        f"{counts['auto']} reminders sent automatically, "
        f"{counts['escalated']} escalated to the CFO, "
        f"{counts['owner']} sent to the owner."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
