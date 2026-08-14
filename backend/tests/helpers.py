"""Фабрики записей БД для тестов."""
import json
from datetime import timedelta

from app.models.tables import (
    BacktestResult,
    Market,
    MarketNews,
    MarketOutcome,
    MarketSnapshot,
    NewsArticle,
    Prediction,
    PredictionResult,
    PricePoint,
)
from app.utils import utcnow


def add_market(db, question="Will Bitcoin reach $100k before 2027-01-01?",
               external_id="1", category="Crypto", status="active",
               end_at=None, resolution=None, yes_prob=0.6,
               outcome_prices=None):
    prices = outcome_prices if outcome_prices is not None else [yes_prob, 1.0 - yes_prob]
    market = Market(
        external_id=external_id,
        event_slug="test-event",
        question=question,
        slug="test-slug",
        category=category,
        status=status,
        end_at=end_at or (utcnow() + timedelta(days=30)),
        resolution=resolution,
        volume=100000.0,
        liquidity=200000.0,
        spread=0.01,
        outcome_prices_json=json.dumps(prices, ensure_ascii=False),
        last_synced_at=utcnow(),
    )
    db.add(market)
    db.flush()
    for i, (label, price) in enumerate(zip(["YES", "NO"], prices)):
        db.add(MarketOutcome(
            market_id=market.id, label=label, token_id=f"token-{external_id}-{i}",
            current_probability=price,
        ))
    db.commit()
    db.refresh(market)
    return market


def add_snapshot(db, market, yes_prob, captured_at=None, volume=100000.0,
                 liquidity=200000.0, spread=0.01):
    snap = MarketSnapshot(
        market_id=market.id,
        captured_at=captured_at or utcnow(),
        yes_probability=yes_prob,
        no_probability=round(1.0 - yes_prob, 6),
        volume=volume,
        liquidity=liquidity,
        spread=spread,
    )
    db.add(snap)
    db.commit()
    return snap


def add_price_points(db, market, points):
    """points: [(timedelta_hours_before_now, price), ...]"""
    now = utcnow()
    for hours_ago, price in points:
        db.add(PricePoint(
            market_id=market.id,
            timestamp=now - timedelta(hours=hours_ago),
            price=price,
        ))
    db.commit()


def add_article(db, title, url=None, published_at=None, tone=None, source="GDELT"):
    article = NewsArticle(
        source=source,
        url=url or f"https://example.com/{title}",
        title=title,
        published_at=published_at or utcnow(),
        tone=tone,
        raw_payload="{}",
    )
    db.add(article)
    db.commit()
    db.refresh(article)
    return article


def link_article(db, market, article, sentiment=None, relevance=0.8):
    link = MarketNews(
        market_id=market.id,
        article_id=article.id,
        relevance_score=relevance,
        sentiment_score=sentiment if sentiment is not None else (article.tone or 0.0) / 10.0,
    )
    db.add(link)
    db.commit()
    return link


def add_prediction(db, market, probability, outcome=None, confidence=60.0,
                   risk_level="medium", created_at=None, features=None, explanation=None):
    prediction = Prediction(
        market_id=market.id,
        created_at=created_at or utcnow(),
        predicted_probability=probability,
        predicted_outcome=outcome or ("YES" if probability >= 0.5 else "NO"),
        confidence=confidence,
        risk_level=risk_level,
        risk_score=100.0 - confidence,
        risk_factors=json.dumps([]),
        model_version="logit-v1",
        features_snapshot=json.dumps(features or {"market_probability": 0.6}, ensure_ascii=False),
        explanation=json.dumps(explanation or {"market_prior": 0.6, "signals": [], "reasons": []}, ensure_ascii=False),
    )
    db.add(prediction)
    db.commit()
    db.refresh(prediction)
    return prediction


def add_result(db, prediction, actual_outcome="YES", is_correct=None, brier=None, log_loss=None):
    result = PredictionResult(
        prediction_id=prediction.id,
        resolved_at=utcnow(),
        actual_outcome=actual_outcome,
        is_correct=is_correct if is_correct is not None else int(prediction.predicted_outcome == actual_outcome),
        brier_score=brier if brier is not None else 0.01,
        log_loss=log_loss if log_loss is not None else 0.1,
        market_brier=0.05,
    )
    db.add(result)
    db.commit()
    return result


def add_backtest(db, market, probability, actual_outcome, prior=0.6, is_correct=None):
    result = BacktestResult(
        market_id=market.id,
        run_at=utcnow(),
        predicted_probability=probability,
        predicted_outcome="YES" if probability >= 0.5 else "NO",
        actual_outcome=actual_outcome,
        is_correct=is_correct if is_correct is not None else int((probability >= 0.5) == (actual_outcome == "YES")),
        brier_score=0.01,
        market_prior=prior,
    )
    db.add(result)
    db.commit()
    return result
