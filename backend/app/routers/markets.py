"""
Эндпоинты по рынкам.
"""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.tables import Market, MarketNews, NewsArticle, Prediction

router = APIRouter()


def _prediction_summary(p: Prediction | None) -> dict | None:
    if p is None:
        return None
    return {
        "id": p.id,
        "predicted_probability": p.predicted_probability,
        "predicted_outcome": p.predicted_outcome,
        "confidence": p.confidence,
        "risk_level": p.risk_level,
        "created_at": p.created_at.isoformat(),
    }


def _market_card(m: Market, prediction: Prediction | None = None) -> dict:
    prices = json.loads(m.outcome_prices_json) if m.outcome_prices_json else [0.0, 0.0]
    yes_prob = float(prices[0]) if prices else 0.0
    return {
        "id": m.id,
        "external_id": m.external_id,
        "question": m.question,
        "category": m.category,
        "status": m.status,
        "image": m.image,
        "start_at": m.start_at.isoformat() if m.start_at else None,
        "end_at": m.end_at.isoformat() if m.end_at else None,
        "resolution": m.resolution,
        "probability": round(yes_prob, 4),
        "volume": m.volume,
        "liquidity": m.liquidity,
        "spread": m.spread,
        "prediction": _prediction_summary(prediction),
    }


@router.get("/markets")
def list_markets(
    category: str | None = None,
    min_probability: float | None = None,
    max_probability: float | None = None,
    sort: str = "volume",
    limit: int = 50,
    db: Session = Depends(get_db),
):
    query = db.query(Market).filter(Market.status == "active")

    if category:
        query = query.filter(Market.category == category)

    markets = query.all()
    # последний прогноз на рынок
    pred_rows = (
        db.query(Prediction)
        .filter(Prediction.market_id.in_([m.id for m in markets]))
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .all()
    )
    latest = {}
    for p in pred_rows:
        latest.setdefault(p.market_id, p)

    cards = []
    for m in markets:
        p = latest.get(m.id)
        card = _market_card(m, p)
        if card["prediction"] is None:
            continue  # показываем рынки с прогнозом
        if min_probability is not None and card["probability"] < min_probability:
            continue
        if max_probability is not None and card["probability"] > max_probability:
            continue
        cards.append(card)

    if sort == "probability":
        cards.sort(key=lambda c: c["probability"], reverse=True)
    elif sort == "end_at":
        cards.sort(key=lambda c: c["end_at"] or "", reverse=False)
    else:
        cards.sort(key=lambda c: c["volume"] or 0.0, reverse=True)

    return cards[:limit]


@router.get("/markets/{market_id}")
def get_market(market_id: int, db: Session = Depends(get_db)):
    market = db.query(Market).filter(Market.id == market_id).first()
    if not market:
        raise HTTPException(status_code=404, detail="Рынок не найден")

    prices = json.loads(market.outcome_prices_json) if market.outcome_prices_json else []
    prediction = (
        db.query(Prediction)
        .filter(Prediction.market_id == market.id)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .first()
    )

    return {
        **_market_card(market),
        "outcomes": [
            {
                "label": o.label,
                "token_id": o.token_id,
                "probability": o.current_probability,
            }
            for o in market.outcomes
        ],
        "description": market.description,
        "probability_current": float(prices[0]) if prices else None,
        "prediction": _prediction_detail(prediction) if prediction else None,
    }


def _prediction_detail(p: Prediction) -> dict:
    explanation = json.loads(p.explanation)
    return {
        "id": p.id,
        "created_at": p.created_at.isoformat(),
        "predicted_probability": p.predicted_probability,
        "predicted_outcome": p.predicted_outcome,
        "confidence": p.confidence,
        "risk_level": p.risk_level,
        "risk_score": p.risk_score,
        "risk_factors": json.loads(p.risk_factors or "[]"),
        "model_version": p.model_version,
        "explanation": explanation,
    }


@router.get("/markets/{market_id}/history")
def get_market_history(market_id: int, db: Session = Depends(get_db)):
    market = db.query(Market).filter(Market.id == market_id).first()
    if not market:
        raise HTTPException(status_code=404, detail="Рынок не найден")
    snapshots = sorted(market.snapshots, key=lambda s: s.captured_at)
    prices = sorted(market.price_points, key=lambda p: p.timestamp)
    return {
        "market_id": market.id,
        "snapshots": [
            {
                "t": s.captured_at.isoformat(),
                "yes_probability": s.yes_probability,
                "volume": s.volume,
                "liquidity": s.liquidity,
                "spread": s.spread,
            }
            for s in snapshots
        ],
        "price_history": [
            {"t": p.timestamp.isoformat(), "price": p.price}
            for p in prices
        ],
    }


@router.get("/markets/{market_id}/news")
def get_market_news(market_id: int, db: Session = Depends(get_db)):
    market = db.query(Market).filter(Market.id == market_id).first()
    if not market:
        raise HTTPException(status_code=404, detail="Рынок не найден")
    rows = (
        db.query(MarketNews, NewsArticle)
        .join(NewsArticle, MarketNews.article_id == NewsArticle.id)
        .filter(MarketNews.market_id == market.id)
        .order_by(NewsArticle.published_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "title": article.title,
            "url": article.url,
            "source": article.source,
            "published_at": article.published_at.isoformat() if article.published_at else None,
            "language": article.language,
            "tone": article.tone,
            "sentiment": link.sentiment_score,
            "relevance": link.relevance_score,
        }
        for link, article in rows
    ]
