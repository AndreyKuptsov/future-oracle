"""
Вычисление признаков по рынку из того, что уже лежит в БД:
market_snapshots, price_history (CLOB) и market_news (связь с news_articles).

Принцип из ТЗ: признаки считаются ТОЛЬКО из данных, существовавших на момент
расчёта. Прогноз хранит snapshot признаков — его можно воспроизвести позже.
"""
import math
import statistics
from datetime import timedelta

from sqlalchemy.orm import Session

from app.models.tables import Market, Feature, MarketNews, NewsArticle
from app.utils import utcnow


def _clip(value: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def _price_series(db: Session, market: Market, now, hours: int = 24 * 30) -> list[tuple]:
    """[(datetime, price)] по возрастанию — из price_history, иначе из снапшотов."""
    since = now - timedelta(hours=hours)
    points = [
        (p.timestamp, p.price)
        for p in market.price_points
        if p.timestamp >= since
    ]
    points.sort(key=lambda x: x[0])
    if points:
        return points
    snaps = [
        (s.captured_at, s.yes_probability)
        for s in market.snapshots
        if s.captured_at >= since
    ]
    snaps.sort(key=lambda x: x[0])
    return snaps


def _price_at(series: list[tuple], ts) -> float | None:
    """Цена ближайшей точки не позднее ts (только данные ДО этого момента)."""
    best = None
    for t, p in series:
        if t > ts:
            break
        best = p
    return best


def _volatility(series: list[tuple], now, hours: int = 24 * 7) -> float | None:
    window = [p for t, p in series if now - timedelta(hours=hours) <= t <= now]
    if len(window) < 3:
        return None
    return statistics.pstdev(window)


def _news_stats(db: Session, market: Market, now) -> dict:
    rows = (
        db.query(MarketNews, NewsArticle)
        .join(NewsArticle, MarketNews.article_id == NewsArticle.id)
        .filter(MarketNews.market_id == market.id)
        .all()
    )
    h24 = now - timedelta(hours=24)
    h48 = now - timedelta(hours=48)
    h72 = now - timedelta(hours=72)

    count_24h = 0
    count_prev_24h = 0
    weighted_num = 0.0
    weighted_den = 0.0
    sent_24 = []
    sent_prev = []
    for link, article in rows:
        published = article.published_at or now
        if published > now:  # защита от look-ahead в бэктесте
            continue
        age_hours = max(0.0, (now - published).total_seconds() / 3600.0)
        if published >= h24:
            count_24h += 1
            sent_24.append(link.sentiment_score or 0.0)
        elif published >= h48:
            count_prev_24h += 1
            sent_prev.append(link.sentiment_score or 0.0)
        if published >= h72:
            freshness = math.exp(-age_hours / 48.0)
            weight = freshness * max(link.relevance_score or 0.1, 0.1)
            weighted_num += (link.sentiment_score or 0.0) * weight
            weighted_den += weight

    news_sentiment = weighted_num / weighted_den if weighted_den > 0 else 0.0
    avg_24 = sum(sent_24) / len(sent_24) if sent_24 else 0.0
    avg_prev = sum(sent_prev) / len(sent_prev) if sent_prev else 0.0
    news_momentum = _clip(avg_24 - avg_prev)

    growth = 0.0
    if count_prev_24h > 0:
        growth = count_24h / count_prev_24h - 1.0
    elif count_24h > 0:
        growth = 1.0

    return {
        "count_24h": count_24h,
        "count_prev_24h": count_prev_24h,
        "growth": growth,
        "sentiment": news_sentiment,
        "momentum": news_momentum,
    }


def compute_features(db: Session, market: Market, now=None) -> dict:
    now = now or utcnow()
    cfg = load_model_norms()
    series = _price_series(db, market, now)

    p_now = None
    if series:
        p_now = _price_at(series, now)
    if p_now is None and market.snapshots:
        past_snaps = [s.yes_probability for s in market.snapshots if s.captured_at <= now]
        if past_snaps:
            p_now = past_snaps[-1]

    p_24h = _price_at(series, now - timedelta(hours=24))
    p_7d = _price_at(series, now - timedelta(hours=24 * 7))

    change_24h = (p_now - p_24h) if (p_now is not None and p_24h is not None) else 0.0
    change_7d = (p_now - p_7d) if (p_now is not None and p_7d is not None) else 0.0

    vol = _volatility(series, now) or 0.0
    news = _news_stats(db, market, now)

    latest_snap = market.snapshots[-1] if market.snapshots else None
    spread = latest_snap.spread if latest_snap and latest_snap.spread is not None else market.spread
    liquidity = latest_snap.liquidity if latest_snap and latest_snap.liquidity is not None else market.liquidity
    if spread is None:
        spread = 0.0
    if liquidity is None:
        liquidity = 0.0

    n_points = len([t for t, _ in series if now - timedelta(hours=24 * 7) <= t <= now])
    data_quality = (
        0.6 * min(1.0, news["count_24h"] / cfg["news_articles_good_count"])
        + 0.4 * min(1.0, n_points / cfg["price_points_good_count"])
    )

    momentum = _clip(change_24h / cfg["momentum_change_for_full_scale"])
    news_sent = _clip(news["sentiment"])

    if abs(news_sent) < 1e-9:
        agreement = 0.3 + 0.7 * min(1.0, abs(momentum) / 0.5)
    else:
        agreement = 1.0 - abs(momentum - news_sent)

    snap_age_hours = None
    if latest_snap is not None:
        snap_age_hours = max(0.0, (now - latest_snap.captured_at).total_seconds() / 3600.0)
    freshness = 1.0 if snap_age_hours is None else _clip(1.0 - snap_age_hours / cfg["freshness_good_hours"], 0.0, 1.0)

    return {
        "market_probability": p_now,
        "market_change_24h": round(change_24h, 6),
        "market_change_7d": round(change_7d, 6),
        "price_momentum": round(momentum, 4),
        "volatility": round(vol, 6),
        "news_count_24h": news["count_24h"],
        "news_count_prev_24h": news["count_prev_24h"],
        "news_growth": round(news["growth"], 4),
        "news_sentiment": round(news_sent, 4),
        "news_momentum": round(news["momentum"], 4),
        "spread": round(spread, 6),
        "liquidity": round(liquidity, 2),
        "data_quality": round(data_quality, 4),
        "signal_agreement": round(_clip(agreement), 4),
        "data_freshness": round(freshness, 4),
    }


def store_features(db: Session, market: Market, values: dict) -> Feature:
    feature = Feature(market_id=market.id, created_at=utcnow(), **values)
    db.add(feature)
    db.commit()
    db.refresh(feature)
    return feature


def load_model_norms() -> dict:
    from app.config import load_model_config
    cfg = load_model_config()
    return {**cfg["quality_norms"], **cfg["signal_norms"]}
