"""HTTP routes."""
from __future__ import annotations

import os
import threading

from flask import Blueprint, abort, jsonify, render_template, request

from app import db, ingest, queries
from app.filters import TradeFilters

bp = Blueprint("npt", __name__)

PAGE_SIZE = 50


def _format_amount(min_cents: int | None, max_cents: int | None) -> str:
    if min_cents is None:
        return ""
    lo = f"${min_cents // 100:,}"
    if max_cents is None:
        return f"{lo}+"
    hi = f"${max_cents // 100:,}"
    return f"{lo} – {hi}"


@bp.app_template_filter("amount")
def amount_filter(t: dict) -> str:
    return _format_amount(t.get("amount_min"), t.get("amount_max"))


@bp.route("/")
def index():
    filters = TradeFilters.from_query(request.args)
    page = max(int(request.args.get("page", 1)), 1)
    offset = (page - 1) * PAGE_SIZE

    trades = queries.list_trades(filters, limit=PAGE_SIZE, offset=offset)
    total = queries.count_trades(filters)

    ctx = {
        "trades": trades,
        "total": total,
        "page": page,
        "page_size": PAGE_SIZE,
        "filters": filters.as_dict(),
        "members": queries.distinct_members(),
        "last_ingest": db.get_meta("last_ingest"),
    }

    if request.headers.get("HX-Request"):
        return render_template("partials/trades_rows.html", **ctx)
    return render_template("index.html", **ctx)


@bp.route("/members/<slug>")
def member(slug: str):
    summary = queries.member_summary(slug)
    if not summary:
        abort(404)
    trades = queries.trades_for_member(slug)
    return render_template("member.html", summary=summary, trades=trades, slug=slug)


@bp.route("/tickers/<symbol>")
def ticker(symbol: str):
    trades = queries.trades_for_ticker(symbol)
    if not trades:
        abort(404)
    return render_template("ticker.html", symbol=symbol.upper(), trades=trades)


@bp.route("/admin/refresh", methods=["POST"])
def admin_refresh():
    expected = os.environ.get("ADMIN_TOKEN", "")
    sent = request.headers.get("X-Admin-Token", "")
    if not expected or sent != expected:
        abort(403)

    sample = request.args.get("sample") in ("1", "true", "yes")

    def _go():
        try:
            ingest.run(sample=sample)
        except Exception as e:
            db.set_meta("last_error", repr(e))

    threading.Thread(target=_go, daemon=True).start()
    return jsonify({"status": "started", "sample": sample})


@bp.route("/healthz")
def healthz():
    with db.cursor() as cur:
        n = cur.execute("SELECT COUNT(*) AS n FROM trades").fetchone()["n"]
    return jsonify(
        {
            "trades": n,
            "last_ingest": db.get_meta("last_ingest"),
            "last_source": db.get_meta("last_source"),
        }
    )
