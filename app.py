"""Cool Breeze HVAC finance dashboard.

From the codes folder, with local MongoDB running:

    python app.py

Then open http://localhost:8001
"""

import sys
from datetime import date, timezone
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pymongo.errors import PyMongoError
from starlette.requests import Request

from agents.briefing import latest as latest_briefing
from agents.cash import build_forecast
from agents.cfo import run as run_department
from config import LOW_CASH_THRESHOLD, TODAY
from db import connect, hide_secrets
from owner_actions import decide
from seed import main as seed_demo

ROOT = Path(__file__).resolve().parent
TEMPLATES = Jinja2Templates(directory=str(ROOT / "templates"))
EASTERN = ZoneInfo("America/New_York")

app = FastAPI(title="Cool Breeze HVAC")


def _stamp(value) -> str:
    if value is None:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(EASTERN).strftime("%b %-d, %-I:%M %p")


def _money(value) -> str:
    return f"${float(value):,.2f}"


def _briefing(database) -> dict:
    """The note saved after the CFO runs, or a template when that run has not happened yet."""
    saved = latest_briefing(database)
    if saved and saved.get("briefing"):
        return {"text": saved["briefing"], "notes": saved.get("items") or []}
    return {"text": "", "notes": []}


def _logged_lowest(database, forecast: list[dict]) -> dict:
    """Use the Cash agent's warning from the latest run, so the card matches the log."""
    warning = database.activity_log.find_one(
        {"agent": "cash", "action": "low_cash_warning"},
        sort=[("_id", -1)],
    )
    if warning is not None and warning.get("amount") is not None:
        raw_date = warning.get("target_id") or ""
        try:
            shown = date.fromisoformat(raw_date).strftime("%b %-d, %Y")
        except ValueError:
            shown = raw_date or "—"
        return {"amount": _money(warning["amount"]), "date": shown}
    worst = min(forecast, key=lambda day: (day["balance"], day["date"])) if forecast else None
    if worst is None:
        return {"amount": "—", "date": "—"}
    return {"amount": _money(worst["balance"]), "date": worst["date"].strftime("%b %-d, %Y")}


def _chart(forecast: list[dict]) -> dict:
    """Points for an inline chart. Y grows upward, with a floor line at the cash limit."""
    width, height = 760, 280
    left, right, top, bottom = 64, 72, 20, 36
    plot_w = width - left - right
    plot_h = height - top - bottom
    values = [day["balance"] for day in forecast] or [0]
    peak = max(max(values), LOW_CASH_THRESHOLD)
    ymax = peak * 1.12 if peak else 1
    count = max(len(forecast) - 1, 1)

    def x_at(index: int) -> float:
        return left + (index / count) * plot_w

    def y_at(amount: float) -> float:
        return top + (1 - (amount / ymax)) * plot_h

    points = " ".join(
        f"{x_at(index):.1f},{y_at(day['balance']):.1f}" for index, day in enumerate(forecast)
    )
    labels = []
    for index, day in enumerate(forecast):
        if index in {0, len(forecast) - 1} or index % 5 == 0:
            labels.append({"x": x_at(index), "text": day["date"].strftime("%b %-d")})
    y_ticks = []
    for fraction in (0, 0.5, 1):
        amount = ymax * fraction
        y_ticks.append({"y": y_at(amount), "text": f"${amount:,.0f}"})
    worst = min(forecast, key=lambda day: (day["balance"], day["date"])) if forecast else None
    marker = None
    if worst is not None:
        index = next(i for i, day in enumerate(forecast) if day["date"] == worst["date"])
        marker = {"x": x_at(index), "y": y_at(worst["balance"])}
    return {
        "width": width,
        "height": height,
        "points": points,
        "floor_y": y_at(LOW_CASH_THRESHOLD),
        "left": left,
        "right": width - right,
        "labels": labels,
        "y_ticks": y_ticks,
        "marker": marker,
        "floor_label": f"${LOW_CASH_THRESHOLD:,.0f}",
    }


def _snapshot() -> dict:
    client, database = connect()
    try:
        forecast = build_forecast(database, include_every_bill=True)
        briefing = _briefing(database)
        automatic = database.activity_log.count_documents(
            {"outcome": "auto", "agent": {"$ne": "owner"}}
        )
        waiting = database.owner_queue.count_documents({})
        queue = []
        for item in database.owner_queue.find().sort("_id", -1):
            queue.append(
                {
                    "target_id": item["target_id"],
                    "amount": _money(item.get("amount") or 0),
                    "reason": item.get("reason") or "",
                    "summary": item.get("summary") or "",
                    "agent": item.get("agent") or "",
                }
            )
        log_rows = []
        for row in database.activity_log.find().sort("_id", -1):
            log_rows.append(
                {
                    "time": _stamp(row.get("timestamp")),
                    "agent": row.get("agent") or "",
                    "action": (row.get("action") or "").replace("_", " "),
                    "item": row.get("target_id") or "",
                    "amount": _money(row.get("amount") or 0),
                    "reason": row.get("reason") or "",
                    "outcome": row.get("outcome") or "",
                    "message": row.get("message") or "",
                }
            )
        lowest = _logged_lowest(database, forecast)
        return {
            "error": "",
            "automatic": automatic,
            "waiting": waiting,
            "summary": f"{automatic} actions taken automatically, {waiting} sent to the owner.",
            "lowest": lowest,
            "queue": queue,
            "log_rows": log_rows,
            "chart": _chart(forecast),
            "today": TODAY.strftime("%B %-d, %Y"),
            "floor": _money(LOW_CASH_THRESHOLD),
            "briefing": briefing,
        }
    finally:
        client.close()


def _page(request: Request, notice: str = "") -> object:
    try:
        data = _snapshot()
    except PyMongoError as exc:
        data = {
            "error": "MongoDB is not running. Start it, then refresh this page. "
            + hide_secrets(str(exc)),
            "automatic": 0,
            "waiting": 0,
            "summary": "0 actions taken automatically, 0 sent to the owner.",
            "lowest": {"amount": "—", "date": "—"},
            "queue": [],
            "log_rows": [],
            "chart": None,
            "today": TODAY.strftime("%B %-d, %Y"),
            "floor": _money(LOW_CASH_THRESHOLD),
            "briefing": {"text": "", "notes": []},
        }
    data["notice"] = notice
    return TEMPLATES.TemplateResponse(request, "dashboard.html", data)


@app.get("/")
def dashboard(request: Request, notice: str = ""):
    return _page(request, notice)


@app.post("/reset")
def reset_demo():
    code = seed_demo()
    notice = "Demo data reloaded." if code == 0 else "The demo data could not be loaded."
    return RedirectResponse(f"/?notice={quote(notice)}", status_code=303)


@app.post("/run")
def run_agents():
    client = None
    try:
        client, database = connect()
        run_department(database)
        notice = "Agents finished."
    except PyMongoError as exc:
        notice = "The agents could not run. " + hide_secrets(str(exc))
    finally:
        if client is not None:
            client.close()
    return RedirectResponse(f"/?notice={quote(notice)}", status_code=303)


@app.post("/owner/{target_id}/approve")
def approve_item(target_id: str):
    _decide(target_id, "approve")
    return RedirectResponse(f"/?notice={quote('Decision saved.')}", status_code=303)


@app.post("/owner/{target_id}/decline")
def decline_item(target_id: str):
    _decide(target_id, "decline")
    return RedirectResponse(f"/?notice={quote('Decision saved.')}", status_code=303)


def _decide(target_id: str, choice: str) -> None:
    client = None
    try:
        client, database = connect()
        decide(database, target_id, choice)
    except PyMongoError:
        return
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    import uvicorn

    sys.exit(uvicorn.run(app, host="127.0.0.1", port=8001))
