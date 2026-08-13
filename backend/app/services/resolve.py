"""
Проверяет прогнозы, у которых истёк target_datetime: сверяет предсказанное направление
с реальным изменением цены и пишет результат в prediction_history.
Это ответ на пункт ТЗ "как система понимает, что ошиблась".

Фактическое изменение считается так: (текущая цена CoinGecko - reference_price_usd,
сохранённый в arguments_json при создании прогноза) / reference_price_usd * 100.
"""
import json
from datetime import datetime

import httpx
from sqlalchemy.orm import Session

from app.models.tables import Prediction, PredictionHistory

ASSET_IDS = {"BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana"}

_prices_cache: dict[str, float] | None = None


def _fetch_all_prices() -> dict[str, float]:
    """Текущие цены всех активов одним запросом (бережём лимит CoinGecko)."""
    global _prices_cache
    if _prices_cache is None:
        response = httpx.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={
                "ids": ",".join(ASSET_IDS.values()),
                "vs_currencies": "usd",
            },
            timeout=20.0,
        )
        response.raise_for_status()
        data = response.json()
        _prices_cache = {
            ticker: float(data[asset_id]["usd"]) for ticker, asset_id in ASSET_IDS.items()
        }
    return _prices_cache


def get_actual_price_change(asset: str, prediction: Prediction) -> float:
    """Текущая цена по CoinGecko против цены на момент прогноза, в процентах."""
    args = json.loads(prediction.arguments_json)
    reference = args.get("reference_price_usd")
    if not reference:
        raise ValueError("нет reference_price_usd в arguments_json — пропускаю проверку")
    prices = _fetch_all_prices()
    if asset not in prices:
        raise ValueError(f"неизвестный актив {asset}")
    current = prices[asset]
    return (current - reference) / reference * 100.0


def _build_error_note(prediction: Prediction, actual_change: float, actual_direction: str) -> str:
    """Объяснение, почему прогноз не сработал: какие сигналы 'соврали'."""
    args = json.loads(prediction.arguments_json)
    failed = []
    for item in args.get("metrics", []):
        value = item.get("value", 0.0)
        if abs(value) < 0.15:
            continue
        signal_dir = "вверх" if value > 0 else "вниз"
        if signal_dir != actual_direction:
            failed.append(f"«{item['label']}» ({value:+.2f}) указывал {signal_dir}")
    note = (
        f"Предсказали {prediction.direction}, по факту {actual_direction} ({actual_change:+.2f}%). "
    )
    if failed:
        note += "Не подтвердились сигналы: " + "; ".join(failed) + ". "
    note += (
        "Возможные причины: новость уже была отыграна рынком раньше, движение задаётся BTC "
        "и перетягивает весь рынок, либо сработали внешние факторы (ликвидации, макроэкономика)."
    )
    return note


def resolve_due_predictions(db: Session):
    global _prices_cache
    _prices_cache = None  # каждый прогон — один свежий запрос к CoinGecko
    now = datetime.utcnow()
    due = (
        db.query(Prediction)
        .filter(Prediction.target_datetime <= now)
        .outerjoin(PredictionHistory)
        .filter(PredictionHistory.id.is_(None))  # ещё не проверялись
        .all()
    )
    resolved = 0
    for prediction in due:
        try:
            actual_change = get_actual_price_change(prediction.asset, prediction)
        except (ValueError, httpx.HTTPError) as e:
            print(f"[resolve] skip prediction {prediction.id}: {e}")
            continue

        actual_direction = "up" if actual_change >= 0 else "down"
        status = "correct" if actual_direction == prediction.direction else "wrong"
        error_note = None
        if status == "wrong":
            error_note = _build_error_note(prediction, actual_change, actual_direction)

        db.add(PredictionHistory(
            prediction_id=prediction.id,
            status=status,
            actual_price_change=round(actual_change, 4),
            resolved_at=now,
            error_note=error_note,
        ))
        resolved += 1
    db.commit()
    if resolved:
        print(f"[resolve] checked predictions: {resolved}")
    return resolved
