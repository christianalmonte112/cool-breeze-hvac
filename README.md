# Cool Breeze HVAC Finance Agents

A small finance department for Cool Breeze HVAC. Four agents (Collections, Cash, Payments, and a CFO) act on their own inside dollar limits, send anything risky to the owner, and write down every action with a reason.

The dollar limits and the demo date (`2026-12-05`) live in `config.py`. Decisions come from those rules. An API key is optional and is not required for this step.

This folder has the project setup, the demo data, the four agents, and the finance dashboard.

## What is here

| File | Purpose |
| --- | --- |
| `config.py` | Dollar limits, the $8,000 starting cash, and the fixed "today" date |
| `check_connection.py` | Connects to MongoDB and prints `Connected` |
| `seed.py` | Clears the database and loads the demo CSVs |
| `run_collections.py` | Runs the Collections agent and prints the activity log |
| `run_cash.py` | Runs the Cash agent and prints the 30-day forecast |
| `run_payments.py` | Runs the Payments agent and prints the activity log |
| `run_all.py` | Runs Cash, Collections, Payments, and the CFO |
| `app.py` | The dashboard at http://localhost:8000 |
| `activity.py` | Shared log writer used by every agent |
| `data/` | Invoices, payments, bills, and vendors |
| `.env.example` | The settings you copy into `.env` (never commit `.env`) |
| `requirements.txt` | Python packages |

MongoDB database name: `cool_breeze`.

Collections used later: `invoices`, `payments_received`, `bills`, `vendors`, `activity_log`, `owner_queue`.

## Test the connection

From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

The sample `.env` points at MongoDB on this machine (`mongodb://127.0.0.1:27017`). Start MongoDB first. Atlas still works if you paste that connection string instead.

```bash
python check_connection.py
```

You should see:

```
Connected
Database: cool_breeze
```

If the string is missing, the script says so and does not print `Connected`.

## Load the demo data

From this folder, with `.env` already filled in:

```bash
python seed.py
```

You should see `Seeded`, then the counts: 20 invoices, 8 payments, 10 bills, 5 vendors. The activity log and the owner queue are cleared and left empty. Running it again wipes those collections and loads the same CSVs.

## Run Collections alone

```bash
python run_collections.py
```

You should see one log row per past-due unpaid invoice. On the demo data that is:

- INV-1012 escalated to the CFO (more than 90 days). The CFO sends this one to the owner in a later step.
- INV-1003 reminder sent automatically.
- INV-1007 escalated to the CFO ($1,000 or more).
- INV-1015 sent to the owner as "marked unpaid but already paid", with no reminder.
- INV-1018 and INV-1017 reminders sent automatically. Those are ordinary small past-due invoices.

## Run Cash alone

```bash
python run_cash.py
```

You should see one row per day from 2026-12-05 through 2027-01-03. The balance stays above $5,000 until the rent bill on 2026-12-17, when it falls to $2,795.00. That day is marked LOW, and the script escalates a low-cash warning to the CFO.

## Run Payments alone

```bash
python run_payments.py
```

A bill is paid only when the vendor is regular, the amount is under $500, and it is not a copy of another bill. On the demo data:

- BILL-2003 is paid. BILL-2004 is the same vendor, vendor invoice, and amount, so it is held as a duplicate and sent to the owner.
- BILL-2006 is paid.
- BILL-2008 and the rent bill BILL-2010 are escalated to the CFO.
- BILL-2009 is held for the owner because QuickParts Supply is not on the vendor list.
- The other small regular bills, BILL-2001, BILL-2002, BILL-2005, and BILL-2007, are paid.

## Run the whole department

```bash
python run_all.py
```

The CFO runs Cash, then Collections, then Payments, then decides the escalations. The last line is the summary. On the demo data it is:

```text
10 actions taken automatically, 6 sent to the owner.
```

The owner queue holds INV-1015 (already paid), INV-1012 (more than 90 days), BILL-2004 (duplicate), BILL-2009 (new vendor), BILL-2008 (paying it does not keep cash at $5,000), and BILL-2010 (over $2,500). The CFO approves the Harbor Gym reminder, INV-1007, because it is under $2,500.

## Open the dashboard

Start local MongoDB, then from this folder:

```bash
python app.py
```

Open http://localhost:8000. The header says Cool Breeze HVAC. Three cards show automatic actions, items waiting on the owner, and the lowest cash balance from the Cash agent's latest warning (the same dollars as the log). Reset demo data reloads the CSVs. Run agents runs the whole department. Approve pays a held bill or sends a reminder. Decline leaves it unpaid and records the choice. The cash chart has a red dashed line at $5,000.
