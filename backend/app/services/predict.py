"""
Единственное место, где создаются записи в predictions.
Формула и веса — из config/weights.json, см. docs/TZ.md раздел 3.

ВАЖНО: этот модуль ничего не запрашивает по сети и не обращается к LLM напрямую —
он только читает уже посчитанные normalized_metrics и считает прогноз. Это то,
что делает прогноз объяснимым и воспроизводимым: одни и те же metrics всегда
дают один и тот же прогноз.

Решение при неполном ТЗ (задокументировано в README): если какой-то из сигналов
отсутствует (например, за 24ч не было новостей по активу) — вместо блокировки
прогноза берём нейтральное значение 0 и помечаем это в arguments. Блокируемся
только при отсутствии главного сигнала — цены.
"""
import json
import math
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.config import load_weights
from app.models.tables import NormalizedMetric, Prediction, RawRecord, Source, NewsAnalysis

METRIC_LABELS_RU = {
    "price_change_24h": "изменение цены за 24ч",
    "volume_change_24h": "изменение объёма торгов",
    "news_sentiment": "тональность новостей",
    "fear_greed_norm": "индекс страха/жадности",
}


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def _latest_metrics(db: Session, asset: str) -> dict[str, NormalizedMetric]:
    """Берёт самую свежую запись по каждому metric_type для актива."""
    result = {}
    rows = (
        db.query(NormalizedMetric)
        .filter(NormalizedMetric.asset == asset)
        .order_by(NormalizedMetric.computed_at.desc(), NormalizedMetric.id.desc())
        .all()
    )
    for row in rows:
        if row.metric_type not in result:
            result[row.metric_type] = row
    return result


def _reference_price(db: Session, asset: str) -> float | None:
    """Цена актива на момент расчёта — из последнего raw_record CoinGecko."""
    record = (
        db.query(RawRecord)
        .join(Source)
        .filter(Source.type == "price_api")
        .order_by(RawRecord.fetched_at.desc(), RawRecord.id.desc())
        .first()
    )
    if not record:
        return None
    payload = json.loads(record.payload_json)
    data = payload.get(asset) or {}
    return data.get("price_usd")


def _latest_news(db: Session, asset: str, hours: int = 24) -> list[dict]:
    """Последние разборы новостей по активу (dedupe по ссылке) — для карточки прогноза."""
    since = datetime.utcnow() - timedelta(hours=hours)
    rows = (
        db.query(NewsAnalysis)
        .filter(NewsAnalysis.asset == asset, NewsAnalysis.computed_at >= since)
        .order_by(NewsAnalysis.id.desc())
        .all()
    )
    seen = set()
    out = []
    for row in rows:
        if row.article_link in seen:
            continue
        seen.add(row.article_link)
        out.append({
            "title": row.article_title,
            "link": row.article_link,
            "score": row.sentiment,
            "comment": row.comment,
            "used_llm": bool(row.used_llm),
        })
        if len(out) >= 8:
            break
    return out


def calculate_prediction(db: Session, asset: str) -> Prediction:
    """
    Считает прогноз для актива на основе последних normalized_metrics.
    Бросает ValueError, если нет вообще данных по цене (нет смысла гадать при пустой БД).
    """
    cfg = load_weights()
    weights = cfg["weights"]
    k = cfg["sigmoid_k"]
    horizon = cfg["prediction_horizon_hours"]

    metrics = _latest_metrics(db, asset)
    if "price_change_24h" not in metrics:
        raise ValueError(
            f"Недостаточно данных для {asset}: нет метрики price_change_24h. "
            f"Сначала запусти fetch_* скрипты и normalize."
        )

    score = 0.0
    arguments_metrics = []
    for metric_type, weight in weights.items():
        metric = metrics.get(metric_type)
        if metric is None:
            value, comment = 0.0, "нет данных за период — принято нейтральное значение 0"
        else:
            value, comment = metric.value, ""
        contribution = weight * value
        score += contribution
        arguments_metrics.append({
            "metric": metric_type,
            "label": METRIC_LABELS_RU.get(metric_type, metric_type),
            "value": round(value, 3),
            "weight": weight,
            "contribution": round(contribution, 3),
            "comment": comment,
        })

    probability_up = _sigmoid(score * k)
    direction = "up" if probability_up >= 0.5 else "down"
    confidence = round((probability_up if direction == "up" else 1 - probability_up) * 100, 1)

    # риск: см. docs/TZ.md 3.3
    price_signal = metrics["price_change_24h"].value
    news_signal = metrics.get("news_sentiment").value if metrics.get("news_sentiment") else 0.0
    conflicting = (price_signal > 0 > news_signal) or (price_signal < 0 < news_signal)

    thresholds = cfg["risk_thresholds"]
    if abs(score) < thresholds["high_score_abs_below"]:
        risk_level, risk_reason = "high", "Сигналы слабые — score близок к нулю, направление ненадёжно"
    elif conflicting:
        risk_level, risk_reason = "high", "Цена и новостной фон противоречат друг другу"
    elif abs(score) >= thresholds["low_score_abs_above"]:
        risk_level, risk_reason = "low", "Все сигналы согласованы и достаточно сильны"
    else:
        risk_level, risk_reason = "medium", "Сигналы умеренные, часть из них слабо выражена"

    arguments = {
        "score": round(score, 4),
        "probability_up": round(probability_up, 4),
        "metrics": arguments_metrics,
        "news": _latest_news(db, asset),
        "reference_price_usd": _reference_price(db, asset),
    }

    prediction = Prediction(
        asset=asset,
        direction=direction,
        confidence=confidence,
        risk_level=risk_level,
        risk_reason=risk_reason,
        arguments_json=json.dumps(arguments, ensure_ascii=False),
        created_at=datetime.utcnow(),
        target_datetime=datetime.utcnow() + timedelta(hours=horizon),
    )
    db.add(prediction)
    db.commit()
    db.refresh(prediction)
    return prediction
