"""
Эндпоинты по прогнозам.
"""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.tables import Market, Prediction

router = APIRouter()


def _market_ref(market: Market) -> dict:
    return {
        "id": market.id,
        "question": market.question,
        "category": market.category,
        "end_at": market.end_at.isoformat() if market.end_at else None,
        "resolution": market.resolution,
    }


@router.get("/predictions")
def list_predictions(limit: int = 50, db: Session = Depends(get_db)):
    rows = (
        db.query(Prediction)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": p.id,
            "market": _market_ref(p.market) if p.market else None,
            "created_at": p.created_at.isoformat(),
            "predicted_probability": p.predicted_probability,
            "predicted_outcome": p.predicted_outcome,
            "confidence": p.confidence,
            "risk_level": p.risk_level,
            "result": {
                "actual_outcome": p.result.actual_outcome,
                "is_correct": bool(p.result.is_correct),
                "brier_score": p.result.brier_score,
            } if p.result else None,
        }
        for p in rows
    ]


@router.get("/predictions/{prediction_id}")
def get_prediction(prediction_id: int, db: Session = Depends(get_db)):
    p = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Прогноз не найден")
    return {
        "id": p.id,
        "market": _market_ref(p.market) if p.market else None,
        "created_at": p.created_at.isoformat(),
        "predicted_probability": p.predicted_probability,
        "predicted_outcome": p.predicted_outcome,
        "confidence": p.confidence,
        "risk_level": p.risk_level,
        "risk_score": p.risk_score,
        "risk_factors": json.loads(p.risk_factors or "[]"),
        "model_version": p.model_version,
        "explanation": json.loads(p.explanation),
        "features_snapshot": json.loads(p.features_snapshot),
        "result": {
            "actual_outcome": p.result.actual_outcome,
            "is_correct": bool(p.result.is_correct),
            "brier_score": p.result.brier_score,
            "log_loss": p.result.log_loss,
            "market_brier": p.result.market_brier,
            "resolved_at": p.result.resolved_at.isoformat() if p.result.resolved_at else None,
        } if p.result else None,
    }
