"""
Разрешение прогнозов: когда рынок закрылся и известно его резолюция (побеждающий
исход), берём последний прогноз по этому рынку, созданному до закрытия, и
выставляем результат: Brier Score и Log Loss против фактического исхода, плюс
Brier для market prior (baseline — даёт ли модель прибавку к рынку).

Ответ на пункт ТЗ «система должна уметь признавать ошибку».
"""
import math

from sqlalchemy.orm import Session

from app.models.tables import Market, Prediction, PredictionResult
from app.services.predict import outcome_labels
from app.utils import utcnow


def _actual_value(actual_outcome: str, first_label: str) -> float:
    return 1.0 if actual_outcome.lower() == first_label.lower() else 0.0


def _score(predicted_prob: float, actual: float) -> dict:
    p = max(0.0001, min(0.9999, predicted_prob))
    brier = (p - actual) ** 2
    log_loss = -(actual * math.log(p) + (1 - actual) * math.log(1 - p))
    return {"brier": round(brier, 6), "log_loss": round(log_loss, 6)}


def resolve_markets(db: Session) -> int:
    """Проверяет закрытые рынки с резолюцией, у которых есть прогноз без результата."""
    now = utcnow()
    resolved = 0
    markets = (
        db.query(Market)
        .filter(Market.status == "closed", Market.resolution.isnot(None))
        .all()
    )
    for market in markets:
        prediction = (
            db.query(Prediction)
            .filter(
                Prediction.market_id == market.id,
                Prediction.created_at <= market.end_at,
            )
            .order_by(Prediction.created_at.desc(), Prediction.id.desc())
            .first()
        )
        if prediction is None:
            continue
        if prediction.result is not None:
            continue

        labels = outcome_labels(market)
        if not labels:
            continue
        first_label, second_label = labels

        actual = _actual_value(market.resolution, first_label)
        scores = _score(prediction.predicted_probability, actual)
        snapshot = __import__("json").loads(prediction.features_snapshot)
        market_prior = snapshot.get("market_probability")

        db.add(PredictionResult(
            prediction_id=prediction.id,
            resolved_at=now,
            actual_outcome=market.resolution,
            is_correct=int(prediction.predicted_outcome.lower() == market.resolution.lower()),
            brier_score=scores["brier"],
            log_loss=scores["log_loss"],
            market_brier=round((market_prior - actual) ** 2, 6) if market_prior is not None else None,
        ))
        resolved += 1

    db.commit()
    if resolved:
        print(f"[resolve] resolved {resolved} predictions")
    return resolved
