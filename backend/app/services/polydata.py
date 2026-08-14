"""
Полиматический рынок: Polymarket.

Gamma API — метаданные рынков (вопрос, исходы, цены, объём, ликвидность, спред,
статус/резолюция). CLOB API — история цен по токену исхода (token_id).

Каждый ответ Gamma сохраняется в raw_records целиком (воспроизводимость),
а в markets/market_outcomes/market_snapshots/price_history — нормализованные копии.
"""
import json
from datetime import datetime, timedelta

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.models.tables import Market, MarketOutcome, MarketSnapshot, PricePoint, RawRecord, Source
from app.utils import utcnow


def parse_ts(value: str | None) -> datetime | None:
    """ISO-8601 -> naive UTC datetime. Умеет 'Z' и с миллисекундами."""
    if not value:
        return None
    v = value.strip()
    try:
        if v.endswith("Z"):
            v = v[:-1] + "+00:00"
        dt = datetime.fromisoformat(v)
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None) - dt.utcoffset()
        return dt
    except ValueError:
        return None


def _get_or_create_source(db: Session, name: str, type: str, url: str) -> Source:
    source = db.query(Source).filter_by(name=name).first()
    if not source:
        source = Source(name=name, type=type, url=url)
        db.add(source)
        db.commit()
        db.refresh(source)
    return source


def _save_raw(db: Session, source: Source, payload: dict) -> None:
    db.add(RawRecord(
        source_id=source.id,
        fetched_at=utcnow(),
        payload_json=json.dumps(payload, ensure_ascii=False),
    ))
    db.commit()


def _derive_category(event_slug: str | None, question: str) -> str:
    text_low = f"{event_slug or ''} {question}".lower()
    if any(k in text_low for k in [
        "republican", "democratic", "president", "presidential", "election", "congress",
        "senate", "governor", "trump", "biden", "kamala", "harris", "vance", "newsom",
        "impeach", "cabinet", "nominee", "fed", "federal reserve", "tariff", "policy",
    ]):
        return "Politics"
    if any(k in text_low for k in [
        "bitcoin", "ethereum", "btc", "eth", "solana", "sol", "xrp", "crypto", "coin",
        "ath", "defi", "stablecoin", "algorand", "chainlink", "dogecoin", "doge",
        "ada", "cardano", "token", "halving",
    ]):
        return "Crypto"
    if any(k in text_low for k in [
        "nfl", "nba", "mlb", "nhl", "soccer", "football", "fifa", "f1", "formula",
        "tennis", "golf", "mma", "ufc", "boxing", "cricket", "hockey", "over", "under",
        "point spread", "goal", "tournament", "championship", "match", "cs2",
        "counter-strike", "dota", "league of legends", "esports", "beat", "win the",
    ]):
        return "Sports"
    if any(k in text_low for k in [
        "oscar", "grammy", "emmy", "movie", "film", "celebrity", "song", "album",
        "fashion", "book",
    ]):
        return "Culture"
    return "Other"


def _upsert_market(db: Session, m: dict) -> Market | None:
    """Нормализует один gamma-объект рынка. Возвращает None, если пропущен."""
    outcomes = json.loads(m.get("outcomes") or "[]")
    prices = json.loads(m.get("outcomePrices") or "[]")
    if len(outcomes) < 2 or len(prices) < 2:
        return None

    external_id = str(m["id"])
    market = db.query(Market).filter_by(external_id=external_id).first()

    event = (m.get("events") or [{}])[0]
    end_at = parse_ts(m.get("endDate"))
    closed = bool(m.get("closed")) or (end_at is not None and end_at <= utcnow())
    resolution = None
    resolved_at = None
    if closed:
        # побеждающий исход — тот, чья цена ~1 (или максимальная)
        winner_idx = max(range(len(prices)), key=lambda i: float(prices[i]))
        resolution = outcomes[winner_idx]
        resolved_at = utcnow()

    values = dict(
        event_id=str(event.get("id") or "") or None,
        event_slug=event.get("slug"),
        question=m.get("question") or "",
        slug=m.get("slug"),
        category=m.get("category") or _derive_category(event.get("slug"), m.get("question") or ""),
        description=(m.get("description") or "")[:4000] or None,
        status="closed" if closed else "active",
        start_at=parse_ts(m.get("startDate")),
        end_at=end_at,
        resolved_at=resolved_at,
        resolution=resolution,
        image=m.get("image"),
        volume=_as_float(m.get("volume")),
        liquidity=_as_float(m.get("liquidity")),
        spread=_as_float(m.get("spread")),
        outcome_prices_json=json.dumps(prices, ensure_ascii=False),
        last_synced_at=utcnow(),
    )

    if market is None:
        market = Market(external_id=external_id, **values)
        db.add(market)
        db.commit()
        db.refresh(market)
    else:
        for k, v in values.items():
            setattr(market, k, v)
        db.commit()

    # исходы
    token_ids = json.loads(m.get("clobTokenIds") or "[]")
    existing = {o.label: o for o in market.outcomes}
    for i, label in enumerate(outcomes):
        token_id = token_ids[i] if i < len(token_ids) else None
        prob = float(prices[i]) if i < len(prices) else 0.0
        if label in existing:
            existing[label].token_id = token_id
            existing[label].current_probability = prob
        else:
            db.add(MarketOutcome(
                market_id=market.id, label=label, token_id=token_id, current_probability=prob,
            ))
    db.commit()

    # снапшот — каждая синхронизация даёт точку для графика и momentum
    yes_prob = float(prices[0]) if prices else 0.0
    no_prob = float(prices[1]) if len(prices) > 1 else 1.0 - yes_prob
    db.add(MarketSnapshot(
        market_id=market.id,
        captured_at=utcnow(),
        yes_probability=round(yes_prob, 6),
        no_probability=round(no_prob, 6),
        volume=market.volume,
        liquidity=market.liquidity,
        spread=market.spread,
    ))
    db.commit()
    return market


def _as_float(value) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _gamma_get(db: Session, source: Source, path: str, params: dict) -> list[dict]:
    url = f"{settings.polymarket_gamma_url}{path}"
    response = httpx.get(url, params=params, timeout=30.0)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list):
        return []
    _save_raw(db, source, {"path": path, "params": params, "data": data})
    return data


def _sync_markets(db: Session, markets_payload: list[dict]) -> list[Market]:
    synced = []
    for m in markets_payload:
        try:
            market = _upsert_market(db, m)
            if market is not None:
                synced.append(market)
        except Exception as e:  # один кривой рынок не должен ронять весь sync
            print(f"[polymarket] skip market {m.get('id')}: {e}")
    return synced


def sync_active_markets(db: Session, limit: int | None = None) -> list[Market]:
    """Топ активных рынков по объёму торгов -> нормализация + снапшоты."""
    source = _get_or_create_source(db, "Polymarket Gamma", "market_api", settings.polymarket_gamma_url)
    payload = _gamma_get(
        db, source, "/markets",
        {
            "active": "true",
            "closed": "false",
            "order": "volume",
            "ascending": "false",
            "limit": str(limit or settings.active_markets_limit),
        },
    )
    return _sync_markets(db, payload)


def sync_resolved_markets(db: Session, limit: int | None = None) -> list[Market]:
    """Уже закрытые (resolved) рынки — для бэктеста и обучения калибровке."""
    source = _get_or_create_source(db, "Polymarket Gamma", "market_api", settings.polymarket_gamma_url)
    payload = _gamma_get(
        db, source, "/markets",
        {
            "closed": "true",
            "umaResolutionStatus": "resolved",
            "order": "volume",
            "ascending": "false",
            "limit": str(limit or settings.backtest_markets_limit),
        },
    )
    return _sync_markets(db, payload)


def _yes_token_id(market: Market) -> str | None:
    yes = next((o for o in market.outcomes if o.token_id), None)
    return yes.token_id if yes else None


def fetch_price_history(db: Session, market: Market, fidelity_minutes: int | None = None) -> list[PricePoint]:
    """Полная история цен из CLOB (по token_id первого исхода). INSERT OR IGNORE по (market_id, ts)."""
    token_id = _yes_token_id(market)
    if not token_id:
        return []
    source = _get_or_create_source(db, "Polymarket CLOB", "price_api", settings.polymarket_clob_url)
    url = f"{settings.polymarket_clob_url}/prices-history"
    response = httpx.get(
        url,
        params={
            "market": token_id,
            "interval": "max",
            "fidelity": str(fidelity_minutes or settings.price_fidelity_minutes),
        },
        timeout=30.0,
    )
    response.raise_for_status()
    data = response.json()
    _save_raw(db, source, {"market_id": market.external_id, "data": data})
    points = data.get("history") or []
    inserted = 0
    for pt in points:
        ts = datetime.fromtimestamp(int(pt["t"]))
        result = db.execute(
            text(
                "INSERT OR IGNORE INTO price_history (market_id, timestamp, price) "
                "VALUES (:m, :ts, :p)"
            ),
            {"m": market.id, "ts": ts, "p": float(pt["p"])},
        )
        inserted += result.rowcount if result.rowcount is not None and result.rowcount > 0 else 0
    db.commit()
    if inserted:
        print(f"[polymarket] {market.slug or market.external_id}: +{inserted} price points")
    return market.price_points
