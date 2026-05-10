"""Read-side SQL helpers."""
from __future__ import annotations

from app import db
from app.filters import TradeFilters


def list_trades(filters: TradeFilters, limit: int = 100, offset: int = 0) -> list[dict]:
    where, params = filters.where()
    sql = (
        f"SELECT * FROM trades WHERE {where} "
        "ORDER BY transaction_date DESC, id DESC "
        "LIMIT ? OFFSET ?"
    )
    with db.cursor() as cur:
        rows = cur.execute(sql, [*params, limit, offset]).fetchall()
    return [dict(r) for r in rows]


def count_trades(filters: TradeFilters) -> int:
    where, params = filters.where()
    sql = f"SELECT COUNT(*) AS n FROM trades WHERE {where}"
    with db.cursor() as cur:
        row = cur.execute(sql, params).fetchone()
    return row["n"] if row else 0


def trades_for_member(slug: str) -> list[dict]:
    with db.cursor() as cur:
        rows = cur.execute(
            "SELECT * FROM trades WHERE member_slug = ? "
            "ORDER BY transaction_date DESC, id DESC",
            (slug,),
        ).fetchall()
    return [dict(r) for r in rows]


def member_summary(slug: str) -> dict | None:
    with db.cursor() as cur:
        row = cur.execute(
            """
            SELECT
                representative,
                chamber,
                COUNT(*)                                              AS trade_count,
                SUM(CASE WHEN type='purchase' THEN 1 ELSE 0 END)      AS purchases,
                SUM(CASE WHEN type='sale'     THEN 1 ELSE 0 END)      AS sales,
                SUM(COALESCE((amount_min + amount_max) / 2, amount_min, 0)) AS midpoint_cents
            FROM trades
            WHERE member_slug = ?
            GROUP BY member_slug
            """,
            (slug,),
        ).fetchone()
    return dict(row) if row else None


def trades_for_ticker(symbol: str) -> list[dict]:
    with db.cursor() as cur:
        rows = cur.execute(
            "SELECT * FROM trades WHERE ticker = ? "
            "ORDER BY transaction_date DESC, id DESC",
            (symbol.upper(),),
        ).fetchall()
    return [dict(r) for r in rows]


def distinct_members() -> list[dict]:
    with db.cursor() as cur:
        rows = cur.execute(
            "SELECT member_slug, representative, chamber, COUNT(*) AS n "
            "FROM trades GROUP BY member_slug ORDER BY representative"
        ).fetchall()
    return [dict(r) for r in rows]


def distinct_tickers() -> list[dict]:
    with db.cursor() as cur:
        rows = cur.execute(
            "SELECT ticker, COUNT(*) AS n FROM trades "
            "WHERE ticker IS NOT NULL GROUP BY ticker ORDER BY n DESC"
        ).fetchall()
    return [dict(r) for r in rows]
