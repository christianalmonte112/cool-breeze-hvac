"""Connect to MongoDB and print Connected when the ping succeeds.

Run from the codes folder after .env has your Atlas connection string:

    python check_connection.py
"""

import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from config import DATABASE_NAME

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def _hide_secrets(message: str) -> str:
    """Drop any user:password that a driver error might echo back."""
    return re.sub(r"://[^@\s/]+@", "://***@", message)


def main() -> int:
    uri = os.environ.get("MONGODB_URI", "").strip()
    if not uri or "USER:PASSWORD" in uri:
        print("MONGODB_URI is missing.")
        print("Copy .env.example to .env and paste your MongoDB Atlas connection string.")
        return 1

    client = None
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=8000)
        client.admin.command("ping")
        # Touch the app database so a bad database name fails here, not later.
        client[DATABASE_NAME].command("ping")
    except PyMongoError as exc:
        print("Could not connect. Check the connection string and Atlas network access.")
        print(_hide_secrets(str(exc)))
        return 1
    finally:
        if client is not None:
            client.close()

    print("Connected")
    print(f"Database: {DATABASE_NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
