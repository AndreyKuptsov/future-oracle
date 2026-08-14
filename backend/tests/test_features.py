"""Тесты вычисления признаков."""
from datetime import timedelta

from app.services.features import compute_features
from app.utils import utcnow
from tests.helpers import add_article, add_market, add_price_points, add_snapshot, link_article


def _newsy_market(db):
    market = add_market(db, yes_prob=0.6)
    add_snapshot(db, market, 0.60)
    now = utcnow()
    add_price_points(db, market, [
        (24 * 8, 0.45),
        (24 * 6, 0.50),
        (24 * 4, 0.55),
        (12, 0.60),
        (1, 0.61),
    ])
    # 3 статьи за последние 24ч, 1 статья 36ч назад
    for i, hours in enumerate([2, 6, 12]):
        a = add_article(db, f"Bitcoin news {i}", published_at=now - timedelta(hours=hours), tone=6.0)
        link_article(db, market, a, sentiment=0.6)
    old = add_article(db, "Bitcoin old", published_at=now - timedelta(hours=36), tone=2.0)
    link_article(db, market, old, sentiment=0.2)
    return market


def test_features_momentum_and_news(db):
    market = _newsy_market(db)
    feats = compute_features(db, market)
    assert feats["market_probability"] == 0.61
    assert feats["market_change_24h"] == pytest_approx(0.61 - 0.55)
    assert feats["price_momentum"] > 0
    assert feats["news_count_24h"] == 3
    assert feats["news_count_prev_24h"] == 1  # статья 36ч назад попадает в окно [24ч, 48ч)
    assert feats["news_sentiment"] > 0
    assert feats["volatility"] > 0
    assert feats["data_quality"] > 0


def test_features_no_lookahead(db):
    """Статья, опубликованная «в будущем» относительно момента расчёта, не учитывается."""
    market = _newsy_market(db)
    now = utcnow()
    future_article = add_article(db, "Bitcoin future", published_at=now + timedelta(hours=2), tone=9.0)
    link_article(db, market, future_article, sentiment=0.9)
    feats = compute_features(db, market, now=now)
    assert feats["news_count_24h"] == 3


def test_features_price_at_decision_time(db):
    """Для бэктеста: prior = цена на момент T, не позже."""
    market = add_market(db, yes_prob=0.6)
    add_snapshot(db, market, 0.60)
    now = utcnow()
    add_price_points(db, market, [
        (24 * 5, 0.40),
        (24 * 4, 0.45),
        (24 * 3, 0.50),
        (24 * 2, 0.55),
        (12, 0.60),
        (1, 0.61),
    ])
    t_decision = now - timedelta(hours=24)
    feats = compute_features(db, market, now=t_decision)
    assert feats["market_probability"] == 0.55
    assert feats["market_change_24h"] == pytest_approx(0.55 - 0.50)


def pytest_approx(value):
    from pytest import approx
    return approx(value)
