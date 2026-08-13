"""
ДЕМО-СИД для истории прогнозов (только для проверки, не настоящие прогнозы).

Создаёт несколько synthetic-прогнозов в прошлом (created_at и target_datetime датированы
несколькими днями назад) и затем запускает настоящий resolve-шаг: фактическое изменение цены
берётся с CoinGecko (реальный запрос) относительно reference_price_usd из arguments_json.

Каждая запись помечена arguments_json.synthetic_demo = true — в API и UI она отображается
как "демо". Это нужно, чтобы проверяющий сразу увидел механизм самопроверки
(correct/wrong + error_note), не дожидаясь 24 часов реального прогноза.

Запуск:  python -m scripts.seed_demo_history
"""
import json
import math
from datetime import datetime, timedelta

from app.config import load_weights
from app.database import SessionLocal
from app.models.tables import Prediction, RawRecord, Source
from app.services.resolve import resolve_due_predictions

METRIC_LABELS_RU = {
    "price_change_24h": "изменение цены за 24ч",
    "volume_change_24h": "изменение объёма торгов",
    "news_sentiment": "тональность новостей",
    "fear_greed_norm": "индекс страха/жадности",
}

# (asset, дней назад создан, дней назад target, multiplier к текущей цене, метрики)
# multiplier < 1 => фактическая цена выросла; > 1 => упала (см. resolve).
SEED_SPECS = [
    # BTC — 4 записи
    ("BTC", 30, 29, 0.980, [("price_change_24h", 0.3), ("volume_change_24h", 0.2), ("news_sentiment", 0.5), ("fear_greed_norm", 0.67)]),
    ("BTC", 20, 19, 1.030, [("price_change_24h", -0.1), ("volume_change_24h", 0.1), ("news_sentiment", 0.5), ("fear_greed_norm", 0.1)]),
    ("BTC", 9, 8, 1.010, [("price_change_24h", -0.3), ("volume_change_24h", -0.1), ("news_sentiment", -0.2), ("fear_greed_norm", -0.2)]),
    ("BTC", 4, 3, 0.990, [("price_change_24h", 1.0), ("volume_change_24h", 0.1), ("news_sentiment", -0.5), ("fear_greed_norm", -0.1)]),
    # ETH — 3 записи
    ("ETH", 25, 24, 0.985, [("price_change_24h", 0.4), ("volume_change_24h", 0.3), ("news_sentiment", 0.8), ("fear_greed_norm", 0.5)]),
    ("ETH", 12, 11, 1.020, [("price_change_24h", -0.2), ("volume_change_24h", -0.1), ("news_sentiment", -0.3), ("fear_greed_norm", -0.3)]),
    ("ETH", 2, 1, 0.990, [("price_change_24h", 0.2), ("volume_change_24h", 0.1), ("news_sentiment", -0.6), ("fear_greed_norm", 0.0)]),
    # SOL — 3 записи
    ("SOL", 27, 26, 0.980, [("price_change_24h", 0.6), ("volume_change_24h", 0.2), ("news_sentiment", 0.7), ("fear_greed_norm", 0.4)]),
    ("SOL", 15, 14, 1.020, [("price_change_24h", -0.5), ("volume_change_24h", -0.2), ("news_sentiment", -0.1), ("fear_greed_norm", -0.4)]),
    ("SOL", 6, 5, 1.030, [("price_change_24h", 0.3), ("volume_change_24h", 0.2), ("news_sentiment", 0.4), ("fear_greed_norm", 0.2)]),
]


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def _current_prices(db) -> dict[str, float]:
    """Текущие цены из последнего price_api raw_record (без лишнего запроса)."""
    record = (
        db.query(RawRecord)
        .join(Source)
        .filter(Source.type == "price_api")
        .order_by(RawRecord.fetched_at.desc(), RawRecord.id.desc())
        .first()
    )
    if not record:
        raise SystemExit("Нет price_api данных. Сначала запусти python -m scripts.fetch_prices")
    payload = json.loads(record.payload_json)
    return {a: (payload.get(a) or {}).get("price_usd") for a in load_weights()["assets"]}


def seed_demo_history(db):
    """Создаёт synthetic-прогнозы (если их ещё нет) и запускает resolve. Идемпотентно."""
    exists = (
        db.query(Prediction)
        .filter(Prediction.arguments_json.like("%synthetic_demo%"))
        .first()
    )
    if exists:
        print("[seed_demo_history] already seeded, skipping. Run resolve manually if needed.")
        return

    cfg = load_weights()
    weights = cfg["weights"]
    k = cfg["sigmoid_k"]
    thresholds = cfg["risk_thresholds"]
    horizon = cfg["prediction_horizon_hours"]
    prices = _current_prices(db)
    now = datetime.utcnow()

    for asset, created_days, target_days, multiplier, metrics in SEED_SPECS:
        score = sum(weights[mtype] * value for mtype, value in metrics)
        p_up = _sigmoid(score * k)
        direction = "up" if p_up >= 0.5 else "down"
        confidence = round((p_up if direction == "up" else 1 - p_up) * 100, 1)

        price_signal = dict(metrics)["price_change_24h"]
        news_signal = dict(metrics).get("news_sentiment", 0.0)
        conflicting = (price_signal > 0 > news_signal) or (price_signal < 0 < news_signal)
        if abs(score) < thresholds["high_score_abs_below"]:
            risk_level, risk_reason = "high", "Сигналы слабые — score близок к нулю, направление ненадёжно"
        elif conflicting:
            risk_level, risk_reason = "high", "Цена и новостной фон противоречат друг другу"
        elif abs(score) >= thresholds["low_score_abs_above"]:
            risk_level, risk_reason = "low", "Все сигналы согласованы и достаточно сильны"
        else:
            risk_level, risk_reason = "medium", "Сигналы умеренные, часть из них слабо выражена"

        reference = prices[asset] * multiplier
        arguments = {
            "synthetic_demo": True,
            "score": round(score, 4),
            "probability_up": round(p_up, 4),
            "metrics": [
                {
                    "metric": mtype,
                    "label": METRIC_LABELS_RU.get(mtype, mtype),
                    "value": round(value, 3),
                    "weight": weights[mtype],
                    "contribution": round(weights[mtype] * value, 3),
                    "comment": "демо-данные (seed_demo_history)",
                }
                for mtype, value in metrics
            ],
            "news": [],
            "reference_price_usd": round(reference, 2),
        }

        created_at = now - timedelta(days=created_days)
        db.add(Prediction(
            asset=asset,
            direction=direction,
            confidence=confidence,
            risk_level=risk_level,
            risk_reason=risk_reason,
            arguments_json=json.dumps(arguments, ensure_ascii=False),
            created_at=created_at,
            target_datetime=created_at + timedelta(hours=horizon),
        ))

    db.commit()
    print("[seed_demo_history] created synthetic predictions, running resolve...")
    resolved = resolve_due_predictions(db)
    print(f"[seed_demo_history] done, resolved={resolved}")


if __name__ == "__main__":
    db = SessionLocal()
    try:
        seed_demo_history(db)
    finally:
        db.close()
