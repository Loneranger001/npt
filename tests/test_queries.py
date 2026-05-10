import pytest

from app import ingest, queries
from app.filters import TradeFilters


@pytest.fixture
def seeded():
    ingest.run(sample=True)


def test_list_trades_no_filter(seeded):
    rows = queries.list_trades(TradeFilters())
    assert len(rows) > 0
    # Sorted DESC by transaction_date.
    dates = [r["transaction_date"] for r in rows if r["transaction_date"]]
    assert dates == sorted(dates, reverse=True)


def test_filter_by_chamber(seeded):
    senate_only = queries.list_trades(TradeFilters(chamber="senate"), limit=1000)
    assert senate_only
    assert {r["chamber"] for r in senate_only} == {"senate"}


def test_filter_by_ticker(seeded):
    nvda = queries.list_trades(TradeFilters(ticker="NVDA"), limit=1000)
    assert nvda
    assert {r["ticker"] for r in nvda} == {"NVDA"}


def test_filter_by_member_substring(seeded):
    pelosi = queries.list_trades(TradeFilters(member="pelosi"), limit=1000)
    assert pelosi
    assert all("pelosi" in r["member_slug"] for r in pelosi)


def test_filter_by_type(seeded):
    sales = queries.list_trades(TradeFilters(type="sale"), limit=1000)
    assert sales
    assert {r["type"] for r in sales} == {"sale"}


def test_filter_by_date_range(seeded):
    rows = queries.list_trades(
        TradeFilters(date_from="2024-10-01", date_to="2024-12-31"), limit=1000
    )
    assert rows
    for r in rows:
        assert "2024-10-01" <= r["transaction_date"] <= "2024-12-31"


def test_member_summary_aggregates(seeded):
    s = queries.member_summary("nancy-pelosi")
    assert s is not None
    assert s["representative"] == "Nancy Pelosi"
    assert s["trade_count"] >= 2
    assert s["purchases"] + s["sales"] <= s["trade_count"]


def test_member_summary_missing(seeded):
    assert queries.member_summary("nobody-here") is None


def test_count_trades_matches_list(seeded):
    f = TradeFilters(chamber="house")
    n = queries.count_trades(f)
    rows = queries.list_trades(f, limit=10_000)
    assert n == len(rows)


def test_distinct_members_and_tickers(seeded):
    members = queries.distinct_members()
    tickers = queries.distinct_tickers()
    assert any(m["member_slug"] == "nancy-pelosi" for m in members)
    assert any(t["ticker"] == "NVDA" for t in tickers)
