"""Open the Cool Breeze database using MONGODB_URI from .env."""

import os
import re
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from config import DATABASE_NAME

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def hide_secrets(message: str) -> str:
    """Drop any user:password that a driver error might echo back."""
    return re.sub(r"://[^@\s/]+@", "://***@", message)


def connect():
    """Return (client, database). Raises PyMongoError when the server is down."""
    uri = os.environ.get("MONGODB_URI", "").strip()
    if not uri or "USER:PASSWORD" in uri:
        raise PyMongoError("MONGODB_URI is missing")
    client = MongoClient(uri, serverSelectionTimeoutMS=8000)
    database = client[DATABASE_NAME]
    database.command("ping")
    return client, database
