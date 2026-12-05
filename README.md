# Cool Breeze HVAC Finance Agents

A finance department for Cool Breeze HVAC, a small heating and cooling business. Four agents do the routine work inside dollar limits written in `config.py`. Anything risky waits for the owner. Every action is saved with a reason. The demo date is December 5, 2026, and the starting cash is $8,000.

Decisions come from those rules, so a run is predictable. OpenAI is used only to write the morning briefing and the wording of reminders. If `OPENAI_API_KEY` is missing or the call fails, the app uses a fixed template and the decisions stay the same.

On the demo data the department finishes with **10 actions taken automatically, 6 sent to the owner**. Cash is forecast to reach **$1,895.00 on December 17, 2026**. That figure leaves out INV-1015, the $900 Park Slope Bakery invoice already collected as PAY-3015. The dashboard card, the cash chart, the activity log, and the BILL-2008 note all use that same forecast.

## The four agents

**Collections** looks at unpaid invoices that are past due, oldest first, then largest amount. If `payments_received` has the same invoice id and the same amount, it does not send a reminder. It flags the invoice as "marked unpaid but already paid" and sends it to the owner. Under $1,000 and 90 days overdue or less, it sends a reminder on its own. $1,000 or more, or more than 90 days overdue, goes to the CFO.

**Cash** builds a 30-day forecast from the $8,000 starting balance. An unpaid invoice that is not more than 90 days late is expected on its due date, or within 7 days if it is already late. Invoices more than 90 days late are left out. An invoice that already has a matching payment is not counted as incoming cash. Bills leave on their due date. If any day drops below $5,000, Cash logs the date and the lowest balance and tells the CFO.

**Payments** pays a bill on its own only when the vendor is regular (`is_regular` true), the amount is under $500, and the bill is not a duplicate. A duplicate is the same vendor, the same vendor invoice number, and the same amount as another bill. The later copy is held and sent to the owner. An unknown or non-regular vendor is held for the owner. A regular vendor bill of $500 or more goes to the CFO.

**CFO** runs Cash, then Collections, then Payments, then reviews what was escalated. It can approve up to $2,500 when nothing about the item is suspicious. A bill is approved only when paying it keeps every forecast day at $5,000 or more. Otherwise the bill is deferred to the owner. Over $2,500, more than 90 days overdue, or suspicious goes to the owner with a short summary. The run ends with the line `X actions taken automatically, Y sent to the owner.`

A briefing step runs after the CFO. It writes a short morning note and one plain-English sentence for each owner item. It does not approve, decline, or change a dollar decision. When the owner clicks Approve or Decline, that choice is saved in Cognee. The next briefing mentions it, for example "You declined QuickParts Supply last time." Cognee uses the same `OPENAI_API_KEY`. If Cognee is not installed or the call fails, the click still stands and the briefing continues without that memory.

## Tools

Python, FastAPI, MongoDB Atlas, OpenAI, Cognee, and Cursor. The sample `.env` can point at Atlas or at MongoDB on your own machine (`mongodb://127.0.0.1:27017`). The database name is `cool_breeze`.

## Run it

From this folder, with MongoDB reachable and `.env` in place (`cp .env.example .env`):

```bash
pip install -r requirements.txt
python seed.py
uvicorn app:app --port 8001
```

Open http://localhost:8001. Press **Run agents**. The morning briefing is at the top. **Reset demo data** reloads the CSVs.

`python run_all.py` runs the same department and prints the log. The last line is the summary.
