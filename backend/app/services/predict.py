"""
Единственное место, где создаются записи в predictions.

Модель (см. config/model.json):
  logit_market   = logit(p_market)
  adjustment     = w_news*news_signal + w_momentum*momentum + w_news_growth*news_growth_signal
  logit_pred     = logit_market + adjustment
  p_pred         = sigmoid(logit_pred)

Рынок — главный prior, внешние сигналы лишь корректируют его. Финальная
вероятность детерминирована: одни и те же признаки всегда дают один и тот же
прогноз. Confidence считается отдельно (data_quality + liquidity + agreement +
freshness) — это НЕ то же самое, что вероятность.

Прогноз хранит features_snapshot и explanation: любую цифру можно воспроизвести
из данных, которые существовали на момент расчёта.
"""
import json
import math

from sqlalchemy.orm import Session

from app.config import load_model_config
from app.models.tables import Market, Prediction
from app.services.features import compute_features, store_features
from app.utils import utcnow

SIGNAL_LABELS = {
    "news": "Новостной сигнал",
    "momentum": "Импульс рынка (24ч)",
    "news_growth": "Рост новостного потока",
}

CONFIDENCE_LABELS = {
    "data_quality": "Качество данных",
    "market_liquidity": "Ликвидность рынка",
    "signal_agreement": "Согласованность сигналов",
    "data_freshness": "Свежесть данных",
}


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def outcome_labels(market: Market) -> tuple[str, str] | None:
    """Метки двух исходов в порядке рынка (не обязательно Yes/No!)."""
    if not market.outcomes or len(market.outcomes) < 2:
        return None
    ordered = sorted(market.outcomes, key=lambda o: o.id)
    return ordered[0].label, ordered[1].label


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def _liquidity_score(spread: float, liquidity: float, cfg: dict) -> float:
    liq_comp = min(1.0, liquidity / cfg["liquidity_good_usd"]) if liquidity > 0 else 0.0
    spread_comp = 1.0 if spread <= cfg["spread_good"] else _clamp(1.0 - (spread - cfg["spread_good"]) / 0.3)
    return round(0.6 * liq_comp + 0.4 * spread_comp, 4)


def _build_risk_factors(feats: dict, cfg: dict, news_signal: float, momentum: float) -> list[str]:
    factors = []
    if feats["news_count_24h"] < 10:
        factors.append(f"низкий новостной поток ({feats['news_count_24h']} статей за 24ч)")
    if feats["spread"] > 0.05:
        factors.append(f"широкий спред ({feats['spread']:.3f})")
    if abs(momentum - news_signal) > 0.5:
        factors.append("рынок и новостной фон противоречат друг другу")
    if feats["volatility"] > 0.15:
        factors.append(f"высокая волатильность цены ({feats['volatility']:.3f})")
    if feats["data_freshness"] < 0.5:
        factors.append("данные рынка устарели")
    return factors


def _build_reasons(feats: dict, p_market: float, news_signal: float, momentum: float) -> list[dict]:
    reasons = []
    change_pp = feats["market_change_24h"] * 100
    if abs(momentum) > 0.05:
        reasons.append({
            "sign": "+" if change_pp >= 0 else "-",
            "text": f"Рыночная вероятность изменилась на {change_pp:+.1f} п.п. за 24ч",
        })
    if abs(news_signal) > 0.05:
        tone_display = feats["news_sentiment"] * 10.0
        reasons.append({
            "sign": "+" if news_signal >= 0 else "-",
            "text": f"Тональность новостей {'позитивная' if news_signal > 0 else 'негативная'} "
                    f"(средний tone {tone_display:+.1f})",
        })
    c24, cprev = feats["news_count_24h"], feats["news_count_prev_24h"]
    if feats["news_growth"] > 0.3:
        reasons.append({"sign": "+", "text": f"Число релевантных статей выросло {cprev} → {c24}"})
    elif feats["news_growth"] < -0.3:
        reasons.append({"sign": "-", "text": f"Число релевантных статей упало {cprev} → {c24}"})
    if c24 < 5:
        reasons.append({"sign": "-", "text": f"Мало релевантных новостей ({c24} за 24ч)"})
    if feats["spread"] > 0.03:
        reasons.append({"sign": "-", "text": f"Широкий спред ({feats['spread']:.3f}) снижает надёжность рынка"})
    if not reasons:
        reasons.append({"sign": "·", "text": "Сигналы слабые — прогноз близок к рыночному prior"})
    return reasons


def model_score(feats: dict, cfg: dict | None = None) -> dict:
    """
    Чистая модель: feats -> (predicted_probability, predicted_outcome, adjustment,
    p_market). Используется и в calculate_prediction, и в бэктесте.
    """
    cfg = cfg or load_model_config()
    norms = {**cfg["quality_norms"], **cfg["signal_norms"]}
    weights = cfg["logit_weights"]

    p_market = feats["market_probability"]
    if p_market is None:
        raise ValueError("Нет цены рынка")

    p_clamped = _clamp(p_market, 0.02, 0.98)
    logit_market = math.log(p_clamped / (1 - p_clamped))

    news_signal = feats["news_sentiment"]
    momentum = feats["price_momentum"]
    news_growth_signal = _clamp(
        feats["news_growth"] / norms["news_growth_for_full_scale"], -1.0, 1.0
    )

    adjustment = (
        weights["news"] * news_signal
        + weights["momentum"] * momentum
        + weights["news_growth"] * news_growth_signal
    )
    pred_prob = _sigmoid(logit_market + adjustment)
    return {
        "predicted_probability": pred_prob,
        "predicted_outcome": "YES" if pred_prob >= 0.5 else "NO",
        "adjustment": adjustment,
        "p_market": p_market,
        "p_clamped": p_clamped,
        "logit_market": logit_market,
        "news_signal": news_signal,
        "momentum": momentum,
        "news_growth_signal": news_growth_signal,
        "raw_adjustment": {
            "news": weights["news"] * news_signal,
            "momentum": weights["momentum"] * momentum,
            "news_growth": weights["news_growth"] * news_growth_signal,
        },
    }


def calculate_prediction(db: Session, market: Market) -> Prediction:
    cfg = load_model_config()
    norms = {**cfg["quality_norms"], **cfg["signal_norms"]}
    weights = cfg["logit_weights"]

    feats = compute_features(db, market)
    try:
        model = model_score(feats, cfg)
    except ValueError:
        raise ValueError(f"Недостаточно данных для рынка {market.question}: нет цены")

    p_market = model["p_market"]
    pred_prob = model["predicted_probability"]
    labels = outcome_labels(market)
    first_label, second_label = labels if labels else ("YES", "NO")
    predicted_outcome = first_label if pred_prob >= 0.5 else second_label
    news_signal = model["news_signal"]
    momentum = model["momentum"]
    news_growth_signal = model["news_growth_signal"]

    # вклад каждого сигнала в п.п. (по одному: с сигналом - без сигнала)
    base_prob = _sigmoid(model["logit_market"])
    signals = []
    for key in ("news", "momentum", "news_growth"):
        with_signal = _sigmoid(model["logit_market"] + model["raw_adjustment"][key])
        signals.append({
            "key": key,
            "label": SIGNAL_LABELS[key],
            "value": round({
                "news": news_signal,
                "momentum": momentum,
                "news_growth": news_growth_signal,
            }[key], 4),
            "weight": weights[key],
            "contribution_pp": round((with_signal - base_prob) * 100.0, 2),
        })

    # confidence
    cw = cfg["confidence_weights"]
    liq = _liquidity_score(feats["spread"], feats["liquidity"], norms)
    parts = {
        "data_quality": feats["data_quality"],
        "market_liquidity": liq,
        "signal_agreement": feats["signal_agreement"],
        "data_freshness": feats["data_freshness"],
    }
    confidence = 100.0 * (
        cw["data_quality"] * parts["data_quality"]
        + cw["market_liquidity"] * parts["market_liquidity"]
        + cw["signal_agreement"] * parts["signal_agreement"]
        + cw["data_freshness"] * parts["data_freshness"]
    )
    confidence = round(_clamp(confidence, 0.0, 100.0), 1)
    risk_score = round(100.0 - confidence, 1)

    rt = cfg["risk_thresholds"]
    if risk_score < rt["risk_low_below"]:
        risk_level = "low"
    elif risk_score < rt["risk_medium_below"]:
        risk_level = "medium"
    else:
        risk_level = "high"

    risk_factors = _build_risk_factors(feats, norms, news_signal, momentum)
    reasons = _build_reasons(feats, p_market, news_signal, momentum)

    data_used = {
        "polymarket": {
            "price_points": len(market.price_points),
            "snapshots": len(market.snapshots),
            "liquidity": round(feats["liquidity"], 2),
            "spread": feats["spread"],
        },
        "news": {
            "articles_24h": feats["news_count_24h"],
            "window_hours": norms["news_window_hours"],
            "avg_tone": round(feats["news_sentiment"] * norms["tone_scale"], 2),
        },
    }

    explanation = {
        "market_prior": round(p_market, 4),
        "predicted_probability": round(pred_prob, 4),
        "delta_pp": round((pred_prob - p_market) * 100.0, 2),
        "signals": signals,
        "reasons": reasons,
        "risk_factors": risk_factors,
        "data_used": data_used,
        "confidence_parts": {k: round(v, 4) for k, v in parts.items()},
    }

    snapshot = {
        **feats,
        "news_growth_signal": round(news_growth_signal, 4),
        "adjustment": round(model["adjustment"], 4),
    }
    store_features(db, market, feats)

    prediction = Prediction(
        market_id=market.id,
        created_at=utcnow(),
        predicted_probability=round(pred_prob, 6),
        predicted_outcome=predicted_outcome,
        confidence=confidence,
        risk_level=risk_level,
        risk_score=risk_score,
        risk_factors=json.dumps(risk_factors, ensure_ascii=False),
        model_version=cfg["model_version"],
        features_snapshot=json.dumps(snapshot, ensure_ascii=False),
        explanation=json.dumps(explanation, ensure_ascii=False),
    )
    db.add(prediction)
    db.commit()
    db.refresh(prediction)
    return prediction
