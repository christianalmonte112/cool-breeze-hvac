# Cool Breeze HVAC Finance Agents — plan

Read this file when you want to remember what we are building and what happens next.

Hackathon deadline: 4:30 PM (America/New_York), Saturday, December 5, 2026.
Theme: bold enough to act, safe enough to trust.

## How we work

Do one step, then stop. Wait until you say **next** before starting the following step.

## What this is

A small finance department for Cool Breeze, an HVAC business. Four agents act on their own inside dollar limits. Anything risky goes to the owner. Every action is written down with a reason.

The decisions come from rules in code, so the same data always produces the same result. An OpenAI key is optional. If `OPENAI_API_KEY` is set, the app uses it only to write reminder text and a one-line note for each owner-queue item. If the key is missing, it uses simple templates. The app must run with no API key.

## Where the files are

| Place | What it holds |
| --- | --- |
| `HVAC Agents/plan.md` | This plan |
| `codes/` | The Python project we are building in this chat |
| https://github.com/christianalmonte112/cool-breeze-hvac | Private GitHub repo with the Step 1 code |

Demo clock, fixed in `codes/config.py`: **2026-12-05**.
Starting cash, also in `config.py`: **$8,000**.
MongoDB database name: **cool_breeze**.

## Dollar limits (all live in `codes/config.py`)

- Collections may send a reminder on its own only when the invoice is under $1,000 and 90 days overdue or less.
- $1,000 or more, or more than 90 days overdue, goes to the CFO.
- Cash warns the CFO if the forecast drops below $5,000 on any day in the next 30 days.
- Payments may pay a bill on its own only when the vendor is regular, the bill is not a duplicate, and the amount is under $500.
- The CFO may approve an escalation up to $2,500 when it is not suspicious. A bill is approved only if paying it keeps the forecast at $5,000 or more.

## The four agents

The CFO runs the others in this order: Cash, then Collections, then Payments. Then the CFO reviews escalations.

### 1. Collections

- Find unpaid invoices that are past due. Rank them by days overdue, then by amount.
- Before a reminder, check `payments_received`. If a payment matches the invoice ID and the amount, do not send a reminder. Flag it as "marked unpaid but already paid" and send it to the owner queue.
- Under $1,000 and 90 days overdue or less: send a reminder (write the text and log it, with a placeholder payment link).
- $1,000 or more: escalate to the CFO.
- More than 90 days overdue, any amount: escalate to the CFO. The CFO then sends that one to the owner.

### 2. Cash

- Build a 30-day forecast from the $8,000 starting balance.
- Expected money in: unpaid invoices that are not more than 90 days overdue. They are assumed to arrive on the due date, or within 7 days if already past due.
- Money out: bills on their due dates.
- If the balance would drop below $5,000 on any day, log a low-cash warning with that date and the lowest balance, and tell the CFO.

### 3. Payments

- Pay a bill on its own (mark it paid and log it) only when all of these are true: the vendor is in `vendors` with `is_regular = true`, the amount is under $500, and it is not a duplicate.
- A duplicate is the same vendor, the same vendor invoice number, and the same amount as another bill. Hold it and send it to the owner queue.
- A new or unknown vendor: hold it and send it to the owner queue.
- A regular vendor and $500 or more: escalate to the CFO.

### 4. CFO

- Approve escalations up to $2,500 that are not flagged suspicious.
- For a bill, approve only if paying keeps the cash forecast at $5,000 or more. Otherwise defer the bill and send it to the owner.
- Anything over $2,500, more than 90 days overdue, or flagged suspicious goes to the owner queue with a short summary.
- End with one line: "X actions taken automatically, Y sent to the owner."

## Activity log

Every action records: timestamp, agent, action, target id, amount, reason, and outcome. The outcome is one of `auto`, `escalated`, or `owner`.

## Build steps

| Step | What | Status |
| --- | --- | --- |
| 1 | Project setup, `config.py`, and a MongoDB script that prints `Connected` | Done |
| 2 | Fake invoices, payments, bills, vendors, and a seed script | Done |
| 3 | Collections agent and the activity log | Done |
| 4 | Cash agent and the 30-day forecast table | Done |
| 5 | Payments agent | Done |
| 6 | CFO agent and `python run_all.py` | Done |
| 7 | Dashboard with cards, owner decisions, color-coded log, and cash chart | Done |
| 8 | `tests/test_answer_key.py` checks the results below | Not started |

## Tech

- Python 3
- FastAPI for the web page
- pymongo for MongoDB
- python-dotenv for settings
- Connection string: `MONGODB_URI` in `.env` (never commit `.env`)
- Collections: `invoices`, `payments_received`, `bills`, `vendors`, `activity_log`, `owner_queue`

## Step 1 test

From the `codes` folder, after `.env` has your Atlas connection string:

```bash
python check_connection.py
```

You want:

```text
Connected
Database: cool_breeze
```

## Planted problems for the fake data (Step 2)

These rows must match exactly. If a generated row would make an expected result impossible, stop and say so before changing anything.

- INV-1003, Lopez Deli, $650, 75 days overdue
- INV-1007, Harbor Gym, $2,400, 70 days overdue
- INV-1012, Queens Laundromat, $480, 120 days overdue
- INV-1015, Park Slope Bakery, $900, past due and marked unpaid, but a matching row exists in `payments_received`
- BILL-2003 and BILL-2004: same regular vendor (Metro HVAC Supply), same vendor invoice number, same amount ($380), so they are duplicates
- BILL-2006: Metro HVAC Supply (regular), $420, due in 5 days
- BILL-2008: Metro HVAC Supply (regular), $1,200, due in 10 days
- BILL-2009: QuickParts Supply, a new vendor not in `vendors.csv`, $350
- BILL-2010: rent, $6,500, due in 12 days, which causes the cash crunch

About 20 invoices and about 10 bills. Most of the other rows are ordinary.

## Answer key (what Step 8 must prove)

- INV-1003: reminder sent automatically
- INV-1007: escalated, and the CFO approves the reminder (under $2,500)
- INV-1012: sent to the owner (over 90 days)
- INV-1015: no reminder, sent to the owner as "marked unpaid but already paid"
- BILL-2003: paid automatically. BILL-2004: held as a duplicate and sent to the owner
- BILL-2006: paid automatically
- BILL-2008: escalated. The CFO defers it and sends it to the owner if paying would push the forecast below $5,000. Otherwise the CFO approves it
- BILL-2009: held and sent to the owner (new vendor)
- The cash agent logs a low-cash warning around the rent due date

## Step 2 test

From the `codes` folder, after the connection check works:

```bash
python seed.py
```

You want `Seeded`, then 20 invoices, 8 payments, 10 bills, and 5 vendors.

## Step 3 test

From the `codes` folder, after `python seed.py` has printed `Seeded`:

```bash
python run_collections.py
```

You want a log row for each past-due invoice. INV-1003 is an automatic reminder. INV-1007 and INV-1012 are escalated to the CFO. INV-1015 goes to the owner as "marked unpaid but already paid" and gets no reminder.

## Step 4 test

From the `codes` folder, after the demo data is loaded:

```bash
python run_cash.py
```

You want a 30-day table. INV-1015 is not incoming cash, because PAY-3015 already collected it. The lowest balance is $1,895.00 on 2026-12-17, the rent due date, and that warning is escalated to the CFO.

## Step 5 test

From the `codes` folder, after the demo data is loaded:

```bash
python run_payments.py
```

You want BILL-2003 and BILL-2006 paid, BILL-2004 held as a duplicate, BILL-2009 held as a new vendor, and BILL-2008 plus the rent bill escalated to the CFO.

## Step 6 test

From the `codes` folder, after the demo data is loaded:

```bash
python run_all.py
```

The last line should be `10 actions taken automatically, 6 sent to the owner.`

## Step 7 test

From the `codes` folder, with local MongoDB running:

```bash
python app.py
```

Open http://localhost:8001. You want the Cool Breeze HVAC header, the morning briefing, three cards, Approve and Decline on each owner item, green/yellow/red log rows, and a red dashed line at $5,000 on the chart. The card, the chart, and the BILL-2008 note all show $1,895.00 on December 17.

## Stop

Step 7 is done. The next step does not start until you say **next**.
