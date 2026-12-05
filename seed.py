"""Clear the Cool Breeze collections and load the demo CSVs.

Run from the codes folder. .env should point at local MongoDB or Atlas:

    python seed.py
"""

import csv
import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from config import DATABASE_NAME, STARTING_CASH_BALANCE

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
load_dotenv(ROOT / ".env")

# These six collections are wiped on every seed. The last two stay empty
# until the agents run.
COLLECTIONS = (
    "invoices",
    "payments_received",
    "bills",
    "vendors",
    "activity_log",
    "owner_queue",
    "briefings",
)

FILES = {
    "invoices": "invoices.csv",
    "payments_received": "payments_received.csv",
    "bills": "bills.csv",
    "vendors": "vendors.csv",
}


def _hide_secrets(message: str) -> str:
    """Drop any user:password that a driver error might echo back."""
    return re.sub(r"://[^@\s/]+@", "://***@", message)


def _as_bool(value: str) -> bool:
    return value.strip().lower() in {"true", "yes", "1"}


def read_csv(name: str) -> list[dict]:
    """Read one demo file and turn amounts into numbers."""
    path = DATA / FILES[name]
    rows = []
    with path.open(newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            row = {key: value.strip() for key, value in raw.items()}
            if "amount" in row:
                row["amount"] = float(row["amount"])
            if "is_regular" in row:
                row["is_regular"] = _as_bool(row["is_regular"])
            rows.append(row)
    return rows


def main() -> int:
    uri = os.environ.get("MONGODB_URI", "").strip()
    if not uri or "USER:PASSWORD" in uri:
        print("MONGODB_URI is missing.")
        print("Copy .env.example to .env. For this demo, use mongodb://127.0.0.1:27017")
        return 1

    tables = {name: read_csv(name) for name in FILES}
    client = None
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=8000)
        database = client[DATABASE_NAME]
        database.command("ping")
        for name in COLLECTIONS:
            database[name].delete_many({})
        for name, rows in tables.items():
            if rows:
                database[name].insert_many(rows)
    except PyMongoError as exc:
        print("Could not connect. Start local MongoDB, or check MONGODB_URI in .env.")
        print(_hide_secrets(str(exc)))
        return 1
    finally:
        if client is not None:
            client.close()

    print("Seeded")
    print(f"Database: {DATABASE_NAME}")
    print(f"Starting cash: ${STARTING_CASH_BALANCE:,.0f}")
    for name in COLLECTIONS:
        count = len(tables[name]) if name in tables else 0
        print(f"  {name}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
