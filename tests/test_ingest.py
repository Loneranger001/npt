from app import ingest


def test_parse_amount_bucket_basic():
    assert ingest.parse_amount_bucket("$1,001 - $15,000") == (100100, 1500000)


def test_parse_amount_bucket_large():
    assert ingest.parse_amount_bucket("$1,000,001 - $5,000,000") == (
        100000100,
        500000000,
    )


def test_parse_amount_bucket_open_ended():
    # Some real disclosures use "$50,000,000 +"; only one number is parseable.
    lo, hi = ingest.parse_amount_bucket("$50,000,000 +")
    assert lo == 5_000_000_000
    assert hi is None


def test_parse_amount_bucket_none():
    assert ingest.parse_amount_bucket(None) == (None, None)
    assert ingest.parse_amount_bucket("") == (None, None)
    assert ingest.parse_amount_bucket("--") == (None, None)


def test_slugify():
    assert ingest.slugify("Nancy Pelosi") == "nancy-pelosi"
    assert ingest.slugify("  Marjorie  Taylor   Greene ") == "marjorie-taylor-greene"
    assert ingest.slugify("O'Brien, Bob") == "o-brien-bob"
    assert ingest.slugify("") == "unknown"


def test_normalize_house_record():
    rec = {
        "representative": "Nancy Pelosi",
        "transaction_date": "2024-11-12",
        "disclosure_date": "2024-12-15",
        "ticker": "NVDA",
        "asset_description": "NVIDIA Corp",
        "type": "purchase",
        "amount": "$1,000,001 - $5,000,000",
        "ptr_link": "https://example.gov/x",
    }
    t = ingest.normalize(rec, "house")
    assert t is not None
    assert t.member_slug == "nancy-pelosi"
    assert t.ticker == "NVDA"
    assert t.type == "purchase"
    assert t.amount_min == 100_000_100
    assert t.amount_max == 500_000_000
    assert t.transaction_date == "2024-11-12"


def test_normalize_skips_record_without_name():
    assert ingest.normalize({"ticker": "AAPL"}, "house") is None


def test_normalize_handles_us_date_format():
    rec = {"representative": "X Y", "transaction_date": "11/12/2024"}
    t = ingest.normalize(rec, "senate")
    assert t.transaction_date == "2024-11-12"


def test_run_with_sample_data_populates_db():
    summary = ingest.run(sample=True)
    assert summary["source"] == "sample"
    assert summary["fetched"] > 0
    assert summary["inserted"] == summary["fetched"]


def test_run_sample_is_idempotent():
    first = ingest.run(sample=True)
    second = ingest.run(sample=True)
    assert first["inserted"] > 0
    assert second["inserted"] == 0   # everything dedupes on source_hash
