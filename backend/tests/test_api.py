"""API-тесты."""
from fastapi.testclient import TestClient

from app.main import app
from tests.helpers import (
    add_article,
    add_market,
    add_prediction,
    add_result,
    add_snapshot,
    link_article,
)


def _seed(db):
    m1 = add_market(db, external_id="1", question="Will Bitcoin reach $100k?", category="Crypto")
    m2 = add_market(db, external_id="2", question="Will X win the election?", category="Politics")
    add_snapshot(db, m1, 0.6)
    add_snapshot(db, m2, 0.4)
    add_prediction(db, m1, probability=0.62, outcome="YES", confidence=55.0)
    add_prediction(db, m2, probability=0.35, outcome="NO", confidence=60.0)
    a = add_article(db, "Bitcoin ETF inflows surge", tone=6.0)
    link_article(db, m1, a, sentiment=0.6)
    return m1, m2


def test_list_markets(db):
    _seed(db)
    with TestClient(app) as client:
        res = client.get("/markets")
        assert res.status_code == 200
        markets = res.json()
        assert len(markets) == 2
        m1 = next(m for m in markets if m["id"] == 1)
        assert m1["prediction"]["predicted_outcome"] == "YES"
        assert m1["probability"] == 0.6


def test_list_markets_filter_category(db):
    _seed(db)
    with TestClient(app) as client:
        res = client.get("/markets", params={"category": "Crypto"})
        markets = res.json()
        assert len(markets) == 1
        assert markets[0]["category"] == "Crypto"


def test_market_detail(db):
    m1, _ = _seed(db)
    with TestClient(app) as client:
        res = client.get(f"/markets/{m1.id}")
        assert res.status_code == 200
        body = res.json()
        assert body["question"] == "Will Bitcoin reach $100k?"
        assert len(body["outcomes"]) == 2
        assert body["prediction"]["predicted_probability"] == 0.62
        assert body["prediction"]["explanation"]["market_prior"] == 0.6


def test_market_detail_404(db):
    with TestClient(app) as client:
        res = client.get("/markets/999")
        assert res.status_code == 404


def test_market_history(db):
    m1, _ = _seed(db)
    with TestClient(app) as client:
        res = client.get(f"/markets/{m1.id}/history")
        assert res.status_code == 200
        body = res.json()
        assert len(body["snapshots"]) == 1
        assert len(body["price_history"]) == 0


def test_market_news(db):
    m1, _ = _seed(db)
    with TestClient(app) as client:
        res = client.get(f"/markets/{m1.id}/news")
        assert res.status_code == 200
        news = res.json()
        assert len(news) == 1
        assert news[0]["sentiment"] == 0.6


def test_predictions_list_and_detail(db):
    m1, _ = _seed(db)
    with TestClient(app) as client:
        res = client.get("/predictions")
        assert res.status_code == 200
        items = res.json()
        assert len(items) == 2
        pid = items[0]["id"]
        detail = client.get(f"/predictions/{pid}").json()
        assert detail["explanation"]["market_prior"] == 0.6
        assert "features_snapshot" in detail


def test_statistics(db):
    m1, m2 = _seed(db)
    with TestClient(app) as client:
        res = client.get("/statistics")
        assert res.status_code == 200
        body = res.json()
        assert body["live"]["count"] == 0
    add_result(db, m1.predictions[0], actual_outcome="YES")
    add_result(db, m2.predictions[0], actual_outcome="YES")
    with TestClient(app) as client:
        body = client.get("/statistics").json()
        assert body["live"]["count"] == 2
        assert body["live"]["accuracy_pct"] == 50.0


def test_admin_sync(db, monkeypatch):
    def fake_pipeline():
        return {"markets": 2, "price_history": 2, "news_linked": 5, "predictions": 2, "resolved": 0}
    monkeypatch.setattr("app.routers.admin.run_full_pipeline", fake_pipeline)
    with TestClient(app) as client:
        res = client.post("/admin/sync")
        assert res.status_code == 200
        assert res.json()["markets"] == 2


def test_health(db):
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}
