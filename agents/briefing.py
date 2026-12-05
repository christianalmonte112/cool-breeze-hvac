"""Morning briefing for the owner.

Runs after the CFO. It only writes words. It does not approve, decline,
pay a bill, or add a row that would change the action counts.
"""

import json
import os
from datetime import datetime, timezone

from config import LOW_CASH_THRESHOLD, TODAY
from memory import past_decisions

AGENT = "briefing"


def _money(value) -> str:
    return f"${float(value):,.2f}"


def _template(database) -> dict:
    auto = database.activity_log.count_documents({"outcome": "auto", "agent": {"$ne": "owner"}})
    waiting = database.owner_queue.count_documents({})
    warning = database.activity_log.find_one(
        {"agent": "cash", "action": "low_cash_warning"},
        sort=[("_id", -1)],
    )
    if warning is not None and warning.get("amount") is not None:
        cash_line = (
            f" Cash is forecast to reach {_money(warning['amount'])} on {warning.get('target_id')}, "
            f"which is under the {_money(LOW_CASH_THRESHOLD)} floor."
        )
    else:
        cash_line = ""
    briefing = (
        f"Good morning. It is {TODAY.strftime('%B %-d, %Y')}. "
        f"{auto} actions were taken automatically and {waiting} items need your decision."
        f"{cash_line}"
    )
    memories = past_decisions()
    if memories:
        briefing = briefing.rstrip() + " " + " ".join(memories.splitlines())
    items = []
    for item in database.owner_queue.find().sort("_id", 1):
        sentence = (item.get("summary") or item.get("reason") or "").strip()
        for line in memories.splitlines():
            if item["target_id"] in line and line not in sentence:
                sentence = sentence.rstrip() + " " + line
        items.append({"target_id": item["target_id"], "sentence": sentence})
    return {"briefing": briefing, "items": items}


def _from_model(fallback: dict) -> dict:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key:
        return fallback
    lines = "\n".join(
        f"- {item['target_id']}: {item['sentence']}" for item in fallback["items"]
    ) or "- none"
    instruction = (
        "Write a short morning briefing for the owner of Cool Breeze HVAC, "
        "plus one plain-English sentence for each item. "
        "Do not approve, decline, pay, or change any amount. "
        "Keep every dollar amount, date, and id exactly as given. "
        "If the facts mention a past Approve or Decline, keep that sentence. "
        "Reply as JSON with keys briefing (string) and items "
        "(a list of objects with target_id and sentence).\n\n"
        f"Facts:\n{fallback['briefing']}\n\nItems:\n{lines}"
    )
    try:
        from openai import OpenAI

        reply = OpenAI(api_key=key).chat.completions.create(
            model="gpt-4o-mini",
            temperature=0.2,
            max_tokens=700,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": "You write a morning brief for a small HVAC company. Return JSON only.",
                },
                {"role": "user", "content": instruction},
            ],
        )
        parsed = json.loads((reply.choices[0].message.content or "").strip() or "{}")
        briefing = str(parsed.get("briefing") or "").strip()
        by_id = {}
        for row in parsed.get("items") or []:
            if isinstance(row, dict) and row.get("target_id") and row.get("sentence"):
                by_id[str(row["target_id"])] = str(row["sentence"]).strip()
        if not briefing:
            return fallback
        items = []
        for item in fallback["items"]:
            sentence = by_id.get(item["target_id"]) or item["sentence"]
            for marker in ("You approved ", "You declined "):
                at = item["sentence"].find(marker)
                if at != -1 and marker not in sentence:
                    sentence = sentence.rstrip() + " " + item["sentence"][at:]
            items.append({"target_id": item["target_id"], "sentence": sentence})
        for marker in ("You approved ", "You declined "):
            at = fallback["briefing"].find(marker)
            if at != -1 and marker not in briefing:
                briefing = briefing.rstrip() + " " + fallback["briefing"][at:]
        return {"briefing": briefing, "items": items}
    except Exception:
        return fallback


def run(database) -> dict:
    """Save the morning briefing. Decisions already made by the other agents stay as they are."""
    written = _from_model(_template(database))
    document = {
        "timestamp": datetime.now(timezone.utc),
        "agent": AGENT,
        "briefing": written["briefing"],
        "items": written["items"],
    }
    database.briefings.delete_many({})
    database.briefings.insert_one(document)
    return document


def latest(database) -> dict | None:
    return database.briefings.find_one(sort=[("_id", -1)])
