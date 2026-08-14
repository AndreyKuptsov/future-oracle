"""Тесты модели: logit-scoring, confidence, risk, explanation."""
from datetime import timedelta

import pytest

from app.services.predict import calculate_prediction, model_score
from app.utils import utcnow
from tests.helpers import add_article, add_market, add_price_points, add_snapshot, link_article


def _market_with_history(db):
    market = add_market(db, yes_prob=0.60)
    add_snapshot(db, market, 0.60)
    now = utcnow()
    add_price_points(db, market, [
        (24 * 8, 0.40),
        (24 * 6, 0.44),
        (24 * 4, 0.50),
        (24 * 2, 0.55),
        (12, 0.60),
        (1, 0.61),
    ])
    return market


def test_model_score_prior_dominant():
    """Без сигналов прогноз = рыночный prior."""
    feats = {
        "market_probability": 0.68,
        "news_sentiment": 0.0,
        "price_momentum": 0.0,
        "news_growth": 0.0,
    }
    score = model_score(feats)
    assert abs(score["predicted_probability"] - 0.68) < 0.01
    assert score["predicted_outcome"] == "YES"


def test_model_score_positive_news_raises_probability():
    feats = {
        "market_probability": 0.50,
        "news_sentiment": +0.9,
        "price_momentum": 0.0,
        "news_growth": 0.0,
    }
    base = model_score({**feats, "news_sentiment": 0.0})["predicted_probability"]
    boosted = model_score(feats)["predicted_probability"]
    assert boosted > base


def test_model_score_negative_momentum_lowers_probability():
    feats = {
        "market_probability": 0.50,
        "news_sentiment": 0.0,
        "price_momentum": -0.8,
        "news_growth": 0.0,
    }
    score = model_score(feats)
    assert score["predicted_probability"] < 0.5


def test_calculate_prediction_full(db):
    market = _market_with_history(db)
    a1 = add_article(db, "Bitcoin surges on ETF inflows", tone=6.0)
    a2 = add_article(db, "Bitcoin ETF adoption grows", tone=4.0)
    for a in (a1, a2):
        link_article(db, market, a)

    prediction = calculate_prediction(db, market)
    assert prediction.market_id == market.id
    assert 0.0 < prediction.predicted_probability < 1.0
    assert prediction.predicted_outcome in ("YES", "NO")
    assert 0.0 <= prediction.confidence <= 100.0
    assert prediction.risk_level in ("low", "medium", "high")
    assert prediction.risk_score >= 0.0
    assert prediction.model_version == "logit-v1"

    explanation = __import__("json").loads(prediction.explanation)
    assert explanation["market_prior"] == pytest.approx(0.61, abs=0.01)
    assert len(explanation["signals"]) == 3
    assert explanation["reasons"]
    assert explanation["confidence_parts"]["data_quality"] >= 0

    # снапшот признаков позволяет воспроизвести прогноз
    snapshot = __import__("json").loads(prediction.features_snapshot)
    assert "market_probability" in snapshot
    assert "news_sentiment" in snapshot


def test_calculate_prediction_reproducible(db):
    """Одни и те же признаки -> один и тот же прогноз."""
    market = _market_with_history(db)
    p1 = calculate_prediction(db, market)
    p2 = calculate_prediction(db, market)
    assert p1.predicted_probability == p2.predicted_probability
    assert p1.predicted_outcome == p2.predicted_outcome


def test_calculate_prediction_no_data_raises(db):
    market = add_market(db, yes_prob=0.5)
    with pytest.raises(ValueError):
        calculate_prediction(db, market)


def test_confidence_reflects_liquidity(db):
    good = add_market(db, external_id="1", yes_prob=0.5, status="active")
    add_snapshot(db, good, 0.5, liquidity=500000.0, spread=0.001)
    add_price_points(db, good, [(2, 0.5), (1, 0.5)])

    thin = add_market(db, external_id="2", yes_prob=0.5, status="active")
    add_snapshot(db, thin, 0.5, liquidity=50.0, spread=0.5)
    add_price_points(db, thin, [(2, 0.5), (1, 0.5)])

    p_good = calculate_prediction(db, good)
    p_thin = calculate_prediction(db, thin)
    assert p_good.confidence > p_thin.confidence
