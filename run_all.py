"""Run the whole finance department and print the CFO's summary.

From the codes folder, after seed.py has loaded the demo data:

    python run_all.py
"""

import sys
from datetime import timezone
from zoneinfo import ZoneInfo

from pymongo.errors import PyMongoError

from agents.cfo import run
from db import connect, hide_secrets

EASTERN = ZoneInfo("America/New_York")


def _stamp(value) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(EASTERN).strftime("%Y-%m-%d %H:%M:%S ET")


def main() -> int:
    client = None
    try:
        client, database = connect()
        counts = run(database)
        rows = list(database.activity_log.find().sort("_id", 1))
        queue = list(database.owner_queue.find().sort("_id", 1))
        briefing = database.briefings.find_one(sort=[("_id", -1)])
    except PyMongoError as exc:
        print("Could not connect. Start local MongoDB and check MONGODB_URI in .env.")
        print(hide_secrets(str(exc)))
        return 1
    finally:
        if client is not None:
            client.close()

    print(f"{'time (ET)':<23} {'agent':<12} {'action':<18} {'item':<12} {'amount':>10}  outcome  reason")
    for row in rows:
        print(
            f"{_stamp(row['timestamp']):<23} {row['agent']:<12} {row['action']:<18} "
            f"{row['target_id']:<12} {row['amount']:>10,.2f}  {row['outcome']:<7}  {row['reason']}"
        )
    print()
    if briefing and briefing.get("briefing"):
        print("Morning briefing:")
        print(f"  {briefing['briefing']}")
        for item in briefing.get("items") or []:
            print(f"  {item['target_id']}: {item['sentence']}")
        print()
    print("Owner needs to decide:")
    for item in queue:
        print(f"  {item['target_id']:<12} {item['reason']}")
    print()
    print(f"{counts['auto']} actions taken automatically, {counts['owner']} sent to the owner.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
