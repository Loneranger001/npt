# npt — Congressional Stock Trades Dashboard

A small Flask + SQLite dashboard for browsing US Congress stock-trade disclosures.

Members of Congress must publicly disclose securities trades within 45 days under
the **STOCK Act of 2012**. Filings live at:

- House: https://disclosures-clerk.house.gov/FinancialDisclosure
- Senate: https://efdsearch.senate.gov/search/

This app pulls aggregated PTR (Periodic Transaction Report) data from the public
**House Stock Watcher** and **Senate Stock Watcher** datasets, stores it in a
local SQLite file, and serves a filterable web UI.

## Run it on macOS

Requirements: Python 3.11+ (`brew install python@3.12` if needed). SQLite ships
with macOS. No Docker, no external services.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# First run: populate the DB with bundled sample data so you can poke around
# immediately without hitting the network.
python scripts/refresh_data.py --sample

# Start the dev server.
flask --app app run --debug
# -> open http://localhost:5000
```

## Refresh real data

```bash
python scripts/refresh_data.py
```

This fetches both House and Senate JSON dumps and `INSERT OR IGNORE`s into the
local DB (idempotent — safe to run repeatedly).

If a default URL stops working, override via env vars or `.env`:

```
HOUSE_DATA_URL=https://...
SENATE_DATA_URL=https://...
```

### Refresh from the dashboard

Set `ADMIN_TOKEN` in `.env`, then:

```bash
curl -X POST -H "X-Admin-Token: $ADMIN_TOKEN" http://localhost:5000/admin/refresh
```

Returns immediately; ingest runs on a background thread.

### Daily auto-refresh on macOS (optional)

A `launchd` job is included but disabled by default. To enable:

1. Edit `scripts/com.npt.refresh.plist` — replace the three `/ABSOLUTE/PATH/TO/npt`
   placeholders with your repo's absolute path.
2. Install and load:
   ```bash
   cp scripts/com.npt.refresh.plist ~/Library/LaunchAgents/
   launchctl load ~/Library/LaunchAgents/com.npt.refresh.plist
   ```
3. To disable: `launchctl unload ~/Library/LaunchAgents/com.npt.refresh.plist`

The job runs daily at 06:00 local. Logs go to `/tmp/npt-refresh.{out,err}`.

Cron equivalent for non-Mac users:

```
0 6 * * * cd /path/to/npt && .venv/bin/python scripts/refresh_data.py >> /tmp/npt-refresh.log 2>&1
```

## What's there

- **`/`** — filterable table: chamber, member name, ticker, transaction type, date range.
  Filters update live via HTMX without a full page reload.
- **`/members/<slug>`** — one member's full trade history with summary stats.
- **`/tickers/<symbol>`** — every disclosed trade of a given ticker, across all members.
- **`/healthz`** — JSON: `{"trades": N, "last_ingest": "...", "last_source": "..."}`.
- **`/admin/refresh`** (POST) — token-gated trigger for an in-process re-ingest.

## Layout

```
app/
├── __init__.py        # Flask app factory
├── routes.py          # /, /members/<slug>, /tickers/<symbol>, /healthz, /admin/refresh
├── db.py              # sqlite3 connection + schema
├── ingest.py          # fetch -> normalize -> upsert
├── queries.py         # read-side SQL helpers
├── filters.py         # query-string -> WHERE clause
├── templates/         # Jinja templates (Pico CSS + HTMX)
├── static/style.css
└── data/sample_trades.json
scripts/
├── refresh_data.py
└── com.npt.refresh.plist
tests/                 # pytest suite (33 tests)
```

## Tests

```bash
pytest
```

## Caveats

- Disclosed amounts are **buckets** (e.g. `$1,001 - $15,000`), not exact figures.
  The dashboard's "midpoint $ traded" stat sums the midpoint of each bucket and
  is therefore an estimate, not a precise number.
- The Stock Watcher S3 endpoints are community-maintained. If they go offline,
  swap in another source via the env-var overrides above (or fall back to scraping
  the official .gov sources — left as a future enhancement).
- Some disclosures don't have a ticker (private equity, crypto, broad funds);
  those rows show `—` in the ticker column.
