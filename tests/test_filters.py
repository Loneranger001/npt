from app.filters import TradeFilters


def test_empty_filters_match_everything():
    where, params = TradeFilters().where()
    assert where == "1=1"
    assert params == []


def test_chamber_filter_only_accepts_known_values():
    where, params = TradeFilters(chamber="bogus").where()
    # Unknown chamber is silently dropped to avoid SQL errors.
    assert "chamber" not in where


def test_ticker_uppercased():
    _, params = TradeFilters(ticker="nvda").where()
    assert "NVDA" in params


def test_from_query_strips_blanks():
    f = TradeFilters.from_query({"chamber": "  ", "ticker": "AAPL"})
    assert f.chamber is None
    assert f.ticker == "AAPL"


def test_combined_filters_compose_with_and():
    where, params = TradeFilters(
        chamber="house", ticker="AAPL", type="purchase"
    ).where()
    assert where.count("AND") == 2
    assert "house" in params
    assert "AAPL" in params
    assert "purchase" in params
