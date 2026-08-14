"""
Бэктест по уже закрытым (resolved) рынкам Polymarket.

Для каждого рынка восстанавливаем состояние данных на T-24h до закрытия:
  prior     = цена YES-исхода на T-24h
  momentum  = изменение цены за [T-48h, T-24h]
  news      = GDELT-статьи за окно [T-72h, T-24h] (исторический запрос)

Затем гоняем ту же модель и сравниваем с фактическим исходом. Это честная
проверка: модель не видела будущего (см. защиту от look-ahead в features).
"""
from datetime import timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models.tables import BacktestResult, Market
from app.services import news as news_service
from app.services import polydata
from app.services.features import compute_features
from app.services.predict import model_score, outcome_labels
from app.utils import utcnow

BACKTEST_WINDOW_HOURS = 24


def run_backtest(db: Session, limit: int | None = None) -> dict:
    markets = polydata.sync_resolved_markets(db, limit or settings.backtest_markets_limit)
    already = {r.market_id for r in db.query(BacktestResult).all()}

    ran = 0
    skipped = 0
    for market in markets:
        if market.id in already:
            skipped += 1
            continue
        try:
            _backtest_one(db, market)
            ran += 1
        except Exception as e:
            print(f"[backtest] skip {market.slug or market.external_id}: {e}")
            skipped += 1
    print(f"[backtest] ran={ran}, skipped={skipped}")
    return {"ran": ran, "skipped": skipped, "total": len(markets)}


def _backtest_one(db: Session, market: Market) -> None:
    if market.end_at is None or not market.resolution:
        raise ValueError("нет end_at/resolution")
    t_decision = market.end_at - timedelta(hours=BACKTEST_WINDOW_HOURS)

    # история цен должна покрывать момент решения
    polydata.fetch_price_history(db, market)
    price_points = [p for p in market.price_points if p.timestamp <= t_decision]
    if len(price_points) < 2:
        raise ValueError("мало истории цен до T-24h")

    # новости за окно [T-72h, T-24h] — best effort, GDELT может быть недоступен
    try:
        news_service.fetch_news_for_market(
            db, market,
            start=t_decision - timedelta(hours=72),
            end=t_decision,
        )
    except Exception as e:
        print(f"[backtest] news failed for {market.slug}: {e}")

    feats = compute_features(db, market, now=t_decision)
    score = model_score(feats)

    labels = outcome_labels(market)
    if not labels:
        raise ValueError("не бинарный рынок (нужно два исхода)")
    first_label, second_label = labels
    predicted_label = first_label if score["predicted_outcome"] == "YES" else second_label
    actual_value = 1.0 if market.resolution.lower() == first_label.lower() else 0.0
    prior = feats["market_probability"]
    if prior is None:
        prior = score["p_market"]

    db.add(BacktestResult(
        market_id=market.id,
        run_at=utcnow(),
        predicted_probability=round(score["predicted_probability"], 6),
        predicted_outcome=predicted_label,
        actual_outcome=market.resolution,
        is_correct=int(predicted_label.lower() == market.resolution.lower()),
        brier_score=round((score["predicted_probability"] - actual_value) ** 2, 6),
        market_prior=round(prior, 6),
    ))
    db.commit()
