import pytest

from app import ingest


@pytest.fixture
def client():
    from app import create_app
    app = create_app()
    app.config["TESTING"] = True
    return app.test_client()


@pytest.fixture
def seeded():
    ingest.run(sample=True)


def test_index_renders(client, seeded):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Recent trades" in r.data
    assert b"Pelosi" in r.data


def test_index_filters_by_ticker(client, seeded):
    r = client.get("/?ticker=NVDA")
    assert r.status_code == 200
    # Only NVDA rows should appear in the rendered table body.
    assert b"NVDA" in r.data
    assert b"AMZN" not in r.data


def test_htmx_returns_only_partial(client, seeded):
    r = client.get("/", headers={"HX-Request": "true"})
    assert r.status_code == 200
    body = r.data.decode()
    assert "<tbody" in body
    assert "<html" not in body  # the layout is NOT included


def test_member_page(client, seeded):
    r = client.get("/members/nancy-pelosi")
    assert r.status_code == 200
    assert b"Nancy Pelosi" in r.data


def test_member_page_404(client, seeded):
    assert client.get("/members/no-such-person").status_code == 404


def test_ticker_page(client, seeded):
    r = client.get("/tickers/NVDA")
    assert r.status_code == 200
    assert b"NVDA" in r.data


def test_healthz(client, seeded):
    r = client.get("/healthz")
    assert r.status_code == 200
    body = r.get_json()
    assert body["trades"] > 0
    assert body["last_ingest"]


def test_admin_refresh_requires_token(client, seeded, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "secret")
    assert client.post("/admin/refresh").status_code == 403
    assert client.post(
        "/admin/refresh?sample=1", headers={"X-Admin-Token": "wrong"}
    ).status_code == 403
    r = client.post(
        "/admin/refresh?sample=1", headers={"X-Admin-Token": "secret"}
    )
    assert r.status_code == 200
    assert r.get_json()["status"] == "started"
