"""
Эндпоинты по активам и прогнозам. См. docs/TZ.md раздел 5.
"""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import load_weights
from app.database import get_db
from app.models.tables import Prediction, PredictionHistory

router = APIRouter()


def _latest_prediction(db: Session, asset: str) -> Prediction | None:
    return (
        db.query(Prediction)
        .filter(Prediction.asset == asset)
        .order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .first()
    )


@router.get("/assets")
def list_assets(db: Session = Depends(get_db)):
    assets = load_weights()["assets"]
    result = []
    for asset in assets:
        prediction = _latest_prediction(db, asset)
        args = {}
        if prediction:
            args = json.loads(prediction.arguments_json)
        result.append({
            "asset": asset,
            "direction": prediction.direction if prediction else None,
            "confidence": prediction.confidence if prediction else None,
            "risk_level": prediction.risk_level if prediction else None,
            "score": args.get("score"),
            "reference_price_usd": args.get("reference_price_usd"),
            "updated_at": prediction.created_at.isoformat() if prediction else None,
            "target_datetime": prediction.target_datetime.isoformat() if prediction else None,
        })
    return result


@router.get("/assets/{asset}/prediction")
def get_prediction(asset: str, db: Session = Depends(get_db)):
    prediction = _latest_prediction(db, asset)
    if not prediction:
        raise HTTPException(status_code=404, detail=f"Нет прогноза для {asset}. Сначала запусти pipeline.")

    args = json.loads(prediction.arguments_json)
    return {
        "asset": prediction.asset,
        "direction": prediction.direction,
        "confidence": prediction.confidence,
        "risk_level": prediction.risk_level,
        "risk_reason": prediction.risk_reason,
        "score": args.get("score"),
        "probability_up": args.get("probability_up"),
        "arguments": args.get("metrics", []),
        "news": args.get("news", []),
        "reference_price_usd": args.get("reference_price_usd"),
        "created_at": prediction.created_at.isoformat(),
        "target_datetime": prediction.target_datetime.isoformat(),
    }


@router.get("/assets/{asset}/history")
def get_history(asset: str, db: Session = Depends(get_db)):
    rows = (
        db.query(Prediction, PredictionHistory)
        .outerjoin(PredictionHistory)
        .filter(Prediction.asset == asset)
        .order_by(Prediction.created_at.desc())
        .limit(50)
        .all()
    )

    items = []
    resolved = []
    brier_terms = []
    for prediction, history in rows:
        status = history.status if history else "pending"
        args = json.loads(prediction.arguments_json)
        items.append({
            "prediction_id": prediction.id,
            "asset": prediction.asset,
            "direction": prediction.direction,
            "confidence": prediction.confidence,
            "risk_level": prediction.risk_level,
            "score": args.get("score"),
            "synthetic": bool(args.get("synthetic_demo")),
            "created_at": prediction.created_at.isoformat(),
            "target_datetime": prediction.target_datetime.isoformat(),
            "status": status,
            "actual_price_change": history.actual_price_change if history else None,
            "error_note": history.error_note if history else None,
        })
        if status in ("correct", "wrong"):
            resolved.append(status)
            prob = prediction.confidence / 100.0
            outcome = 1.0 if status == "correct" else 0.0
            brier_terms.append((prob - outcome) ** 2)

    accuracy_pct = round(resolved.count("correct") / len(resolved) * 100, 1) if resolved else None
    brier_score = round(sum(brier_terms) / len(brier_terms), 4) if brier_terms else None

    return {
        "asset": asset,
        "accuracy_pct": accuracy_pct,
        "brier_score": brier_score,
        "resolved_count": len(resolved),
        "predictions": items,
    }
