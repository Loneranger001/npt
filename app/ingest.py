"""Fetch -> normalize -> upsert congressional stock trade disclosures."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import httpx

from app import db

DEFAULT_HOUSE_URL = (
    "https://house-stock-watcher-data.s3-us-west-2.amazonaws.com/data/all_transactions.json"
)
DEFAULT_SENATE_URL = (
    "https://senate-stock-watcher-data.s3-us-west-2.amazonaws.com/aggregate/all_transactions.json"
)

SAMPLE_PATH = Path(__file__).parent / "data" / "sample_trades.json"


@dataclass
class Trade:
    chamber: str
    representative: str
    member_slug: str
    transaction_date: str | None
    disclosure_date: str | None
    ticker: str | None
    asset_description: str | None
    type: str | None
    amount_bucket: str | None
    amount_min: int | None
    amount_max: int | None
    ptr_link: str | None

    def source_hash(self) -> str:
        canonical = "|".join(
            (
                self.chamber,
                self.member_slug,
                self.transaction_date or "",
                self.ticker or "",
                self.asset_description or "",
                self.type or "",
                self.amount_bucket or "",
            )
        )
        return hashlib.sha1(canonical.encode("utf-8")).hexdigest()


_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(name: str) -> str:
    s = _SLUG_RE.sub("-", name.strip().lower()).strip("-")
    return s or "unknown"


_AMOUNT_NUM_RE = re.compile(r"\$?([\d,]+)")


def parse_amount_bucket(text: str | None) -> tuple[int | None, int | None]:
    """Parse strings like '$1,001 - $15,000' into (min_cents, max_cents).

    Open-ended buckets like '$50,000,000 +' return (50_000_000_00, None).
    """
    if not text:
        return None, None
    nums = [int(m.replace(",", "")) for m in _AMOUNT_NUM_RE.findall(text)]
    if not nums:
        return None, None
    if len(nums) == 1:
        return nums[0] * 100, None
    return nums[0] * 100, nums[1] * 100


def _norm_date(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return dt.datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _norm_type(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip().lower()
    if "purchase" in v or v == "p" or "buy" in v:
        return "purchase"
    if "sale" in v or v.startswith("s") or "sell" in v:
        return "sale"
    if "exchange" in v:
        return "exchange"
    return v


def normalize(record: dict, chamber: str) -> Trade | None:
    """Coerce one raw record (from House or Senate Stock Watcher) into a Trade.

    Both feeds use slightly different keys, so we look up several candidates.
    Returns None if the record lacks a representative name.
    """
    name = (
        record.get("representative")
        or record.get("senator")
        or record.get("member")
        or ""
    ).strip()
    if not name:
        return None

    ticker = record.get("ticker") or record.get("symbol")
    if ticker:
        ticker = ticker.strip().upper()
        if ticker in {"--", "N/A", ""}:
            ticker = None

    amount_bucket = record.get("amount") or record.get("amount_range")
    amin, amax = parse_amount_bucket(amount_bucket)

    return Trade(
        chamber=chamber,
        representative=name,
        member_slug=slugify(name),
        transaction_date=_norm_date(record.get("transaction_date")),
        disclosure_date=_norm_date(
            record.get("disclosure_date") or record.get("ptr_date")
        ),
        ticker=ticker,
        asset_description=record.get("asset_description") or record.get("asset_name"),
        type=_norm_type(record.get("type") or record.get("transaction_type")),
        amount_bucket=amount_bucket,
        amount_min=amin,
        amount_max=amax,
        ptr_link=record.get("ptr_link") or record.get("link"),
    )


def upsert(trades: Iterable[Trade]) -> int:
    rows = []
    for t in trades:
        rows.append(
            (
                t.chamber, t.representative, t.member_slug,
                t.transaction_date, t.disclosure_date,
                t.ticker, t.asset_description, t.type,
                t.amount_bucket, t.amount_min, t.amount_max,
                t.ptr_link, t.source_hash(),
            )
        )
    if not rows:
        return 0
    with db.cursor() as cur:
        cur.executemany(
            """
            INSERT OR IGNORE INTO trades (
                chamber, representative, member_slug,
                transaction_date, disclosure_date,
                ticker, asset_description, type,
                amount_bucket, amount_min, amount_max,
                ptr_link, source_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        return cur.rowcount


def fetch_json(url: str, timeout: float = 60.0) -> list[dict]:
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        r = client.get(url, headers={"User-Agent": "npt-dashboard/0.1"})
        r.raise_for_status()
        data = r.json()
    if not isinstance(data, list):
        raise ValueError(f"Expected JSON array from {url}, got {type(data).__name__}")
    return data


def load_sample() -> list[Trade]:
    if not SAMPLE_PATH.exists():
        return []
    raw = json.loads(SAMPLE_PATH.read_text())
    out: list[Trade] = []
    for rec in raw:
        chamber = rec.pop("chamber", "house")
        t = normalize(rec, chamber)
        if t:
            out.append(t)
    return out


def run(*, sample: bool = False) -> dict:
    """Refresh the local DB. Returns a summary dict."""
    db.init_schema()

    if sample:
        trades = load_sample()
        inserted = upsert(trades)
        db.set_meta("last_ingest", dt.datetime.utcnow().isoformat(timespec="seconds") + "Z")
        db.set_meta("last_source", "sample")
        return {"source": "sample", "fetched": len(trades), "inserted": inserted}

    house_url = os.environ.get("HOUSE_DATA_URL", DEFAULT_HOUSE_URL)
    senate_url = os.environ.get("SENATE_DATA_URL", DEFAULT_SENATE_URL)

    fetched = 0
    inserted = 0
    errors: list[str] = []

    for chamber, url in (("house", house_url), ("senate", senate_url)):
        try:
            raw = fetch_json(url)
        except Exception as e:
            errors.append(f"{chamber}: {e}")
            continue
        trades = [t for r in raw if (t := normalize(r, chamber)) is not None]
        fetched += len(trades)
        inserted += upsert(trades)

    db.set_meta("last_ingest", dt.datetime.utcnow().isoformat(timespec="seconds") + "Z")
    db.set_meta("last_source", "live")
    return {
        "source": "live",
        "fetched": fetched,
        "inserted": inserted,
        "errors": errors,
    }
