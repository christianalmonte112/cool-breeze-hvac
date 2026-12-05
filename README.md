# Cool Breeze HVAC Finance Agents

A small finance department for Cool Breeze HVAC. Four agents (Collections, Cash, Payments, and a CFO) act on their own inside dollar limits, send anything risky to the owner, and write down every action with a reason.

The dollar limits and the demo date (`2026-12-05`) live in `config.py`. Decisions come from those rules. An API key is optional and is not required for this step.

This folder is Step 1: project setup and a MongoDB connection check. The agents are not built yet.

## What is here

| File | Purpose |
| --- | --- |
| `config.py` | Dollar limits, forecast length, and the fixed "today" date |
| `check_connection.py` | Connects to MongoDB and prints `Connected` |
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

Open `.env` and replace the sample `MONGODB_URI` with your MongoDB Atlas connection string. In Atlas, allow your current IP under Network Access.

```bash
python check_connection.py
```

You should see:

```
Connected
Database: cool_breeze
```

If the string is missing, the script says so and does not print `Connected`.
