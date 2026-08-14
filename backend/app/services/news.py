"""
Новости по рынку.

Первичный источник — GDELT DOC API: числовой tone, домены, язык, даты. GDELT
троттлит до 1 запроса в 5 секунд на IP, поэтому есть устойчивый фолбэк — RSS-фиды
(крипто + общие/политика), где сентимент считается лексически (sentiment.score).

Каждая статья попадает в news_articles (url уникален), связь с рынком — в
market_news с relevance_score (доля ключевых слов в заголовке) и sentiment_score.
Никакой LLM: финальная вероятность детерминирована по этим числам.
"""
import json
import re
import time
from datetime import datetime, timedelta

import feedparser
import httpx

from app.config import settings
from app.models.tables import Market, MarketNews, NewsArticle, RawRecord, Source
from app.services import sentiment as lex
from app.utils import utcnow

GAMMA = settings.polymarket_gamma_url

RSS_FEEDS = {
    "CoinTelegraph": "https://cointelegraph.com/rss",
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "Decrypt": "https://decrypt.co/feed",
    "The Guardian": "https://www.theguardian.com/us-news/rss",
}

STOPWORDS = {
    "the", "will", "this", "that", "with", "before", "after", "from", "there",
    "they", "been", "have", "has", "had", "would", "could", "should", "what",
    "when", "where", "which", "while", "than", "then", "more", "most", "less",
    "over", "under", "above", "below", "about", "against", "between", "into",
    "during", "without", "within", "only", "just", "any", "some", "such", "also",
    "market", "question", "price", "reach", "reach", "win", "wins", "winning",
    "event", "happen", "happens", "happened", "due", "end", "before", "until",
    "one", "two", "first", "second", "third", "next", "new", "year", "day", "time",
}


def _extract_keywords(market: Market) -> list[str]:
    """2-3 значимых слова из вопроса — для GDELT-запроса и релевантности."""
    tokens = re.findall(r"[a-zA-Z]{3,}", market.question or "")
    seen = []
    for tok in tokens:
        low = tok.lower()
        if low in STOPWORDS or low in seen:
            continue
        seen.append(low)
    return seen[:3]


def _gdelt_tone(article: dict) -> float | None:
    raw = article.get("tone")
    if not raw:
        return None
    try:
        return float(str(raw).split(",")[0])
    except (TypeError, ValueError):
        return None


def _get_or_create_source(db, name: str, type: str, url: str) -> Source:
    source = db.query(Source).filter_by(name=name).first()
    if not source:
        source = Source(name=name, type=type, url=url)
        db.add(source)
        db.commit()
        db.refresh(source)
    return source


def _store_article(db, *, title: str, url: str, source_name: str | None,
                   published_at, language: str | None, tone: float | None,
                   query: str, raw_payload: dict) -> NewsArticle | None:
    article = db.query(NewsArticle).filter_by(url=url).first()
    if article is None:
        article = NewsArticle(
            source=source_name,
            url=url,
            title=title[:500],
            published_at=published_at,
            language=language,
            tone=tone,
            query=query,
            raw_payload=json.dumps(raw_payload, ensure_ascii=False)[:8000],
        )
        db.add(article)
        db.flush()
    return article


def _link(db, market: Market, article: NewsArticle, relevance: float, sentiment: float) -> None:
    exists = (
        db.query(MarketNews)
        .filter_by(market_id=market.id, article_id=article.id)
        .first()
    )
    if exists is None:
        db.add(MarketNews(
            market_id=market.id,
            article_id=article.id,
            relevance_score=round(relevance, 4),
            sentiment_score=round(sentiment, 4),
        ))


def _gdelt_articles(query: str, start: datetime | None = None,
                    end: datetime | None = None) -> list[dict]:
    """Запрос к GDELT DOC API. Historical — через startdatetime/enddatetime."""
    if _gdelt_is_down():
        raise RuntimeError("GDELT circuit breaker open (repeated 429)")
    params = {
        "query": query,
        "mode": "artlist",
        "maxrecords": "40",
        "format": "json",
        "sort": "datedesc",
    }
    if start and end:
        params["startdatetime"] = start.strftime("%Y%m%d%H%M%S")
        params["enddatetime"] = end.strftime("%Y%m%d%H%M%S")
    else:
        params["timespan"] = "7d"
    response = httpx.get(
        settings.gdelt_url,
        params=params,
        timeout=30.0,
        headers={"User-Agent": "FutureOracle/0.1 (research demo)"},
    )
    response.raise_for_status()
    _gdelt_success()
    data = response.json()
    return data.get("articles") or []


# Circuit breaker: GDELT с этого IP стабильно отдаёт 429. После 3 подряд
# ошибок перестаём его дёргать на COOLDOWN секунд и работаем только через RSS.
_gdelt_failures: int = 0
_gdelt_down_until: float = 0.0


def _gdelt_is_down() -> bool:
    return time.time() < _gdelt_down_until


def _gdelt_success() -> None:
    global _gdelt_failures, _gdelt_down_until
    _gdelt_failures = 0
    _gdelt_down_until = 0.0


def _gdelt_failed() -> None:
    global _gdelt_failures, _gdelt_down_until
    _gdelt_failures += 1
    if _gdelt_failures >= 3:
        _gdelt_down_until = time.time() + 300
        print("[news] GDELT circuit breaker open for 5 minutes (persistent 429)")


def _rss_articles(query_terms: list[str]) -> list[dict]:
    """Фолбэк: заголовки RSS-фидов, в которых есть хоть одно ключевое слово.

    Фиды кэшируются на 15 минут: один запуск пайплайна обрабатывает десятки
    рынков, и дёргать одни и те же фиды на каждый рынок незачем.
    """
    out = []
    for name, url in RSS_FEEDS.items():
        feed = _cached_feed(url)
        for entry in feed.entries[:30]:
            title = entry.get("title", "")
            if not title:
                continue
            low = title.lower()
            if not any(term in low for term in query_terms):
                continue
            out.append({
                "title": title,
                "url": entry.get("link", ""),
                "domain": name,
                "seendate": _rss_pubdate(entry),
                "language": None,
                "tone": None,
                "source_name": name,
            })
    return out


_rss_cache: dict[str, tuple[float, object]] = {}


def _cached_feed(url: str, ttl_seconds: int = 900):
    now = time.time()
    cached = _rss_cache.get(url)
    if cached and now - cached[0] < ttl_seconds:
        return cached[1]
    feed = feedparser.parse(url)
    _rss_cache[url] = (now, feed)
    return feed


def _rss_pubdate(entry) -> str | None:
    try:
        dt = entry.get("published_parsed") or entry.get("updated_parsed")
        if dt:
            return time.strftime("%Y%m%d%H%M%S", dt)
    except Exception:
        pass
    return None


def _parse_seendate(value: str | None):
    """GDELT seendate (YYYYMMDDHHMMSS) -> naive UTC datetime."""
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y%m%d%H%M%S")
    except ValueError:
        return None


def _keyword_relevance(title: str, keywords: list[str]) -> float:
    if not keywords:
        return 0.0
    low = title.lower()
    matched = sum(1 for kw in keywords if kw in low)
    return matched / len(keywords)


def has_fresh_news(db, market: Market, hours: int = 24) -> bool:
    """Есть ли уже свежие связанные статьи (чтобы не долбить GDELT каждый цикл)."""
    since = utcnow() - timedelta(hours=hours)
    return (
        db.query(MarketNews)
        .join(NewsArticle, MarketNews.article_id == NewsArticle.id)
        .filter(
            MarketNews.market_id == market.id,
            NewsArticle.published_at >= since,
        )
        .first() is not None
    )


def fetch_news_for_market(db, market: Market,
                          start: datetime | None = None,
                          end: datetime | None = None) -> int:
    """
    Собирает новости по рынку и линкует их. Возвращает число связанных статей.

    start/end задают историческое окно (для бэктеста). Для живого пайплайна —
    None: GDELT берёт последние 7 дней, фолбэк-RSS — свежие записи фидов.
    """
    keywords = _extract_keywords(market)
    if not keywords:
        return 0
    query = " OR ".join(f'"{kw}"' for kw in keywords)

    source_name = "GDELT"
    articles: list[dict] = []
    used_gdelt = True
    try:
        articles = _gdelt_articles(query, start, end)
        # запрос к GDELT прошёл — ждём положенный интервал (лимит 1/5с)
        time.sleep(settings.gdelt_sleep_seconds)
    except Exception as e:
        print(f"[news] GDELT failed for {market.slug}: {e}; using RSS fallback")
        _gdelt_failed()
        used_gdelt = False

    if not articles:
        used_gdelt = False
        try:
            articles = _rss_articles([kw.lower() for kw in keywords])
        except Exception as e:
            print(f"[news] RSS fallback failed for {market.slug}: {e}")

    if not articles:
        return 0

    source = _get_or_create_source(
        db, "GDELT" if used_gdelt else "RSS", "news_api" if used_gdelt else "news_rss",
        settings.gdelt_url if used_gdelt else "rss-fallback",
    )
    db.add(RawRecord(
        source_id=source.id,
        fetched_at=utcnow(),
        payload_json=json.dumps({"market": market.external_id, "articles": articles}, ensure_ascii=False)[:20000],
    ))

    linked = 0
    for raw in articles:
        title = raw.get("title") or ""
        url = (raw.get("url") or "").strip()
        if not title or not url:
            continue
        relevance = _keyword_relevance(title, keywords)
        if relevance <= 0:
            continue
        tone = _gdelt_tone(raw) if used_gdelt else None
        tone_norm = max(-1.0, min(1.0, tone / settings_tone_scale())) if tone is not None else None
        sentiment_value = tone_norm if tone_norm is not None else lex.score(title)["score"]
        published_at = _parse_seendate(raw.get("seendate"))
        if published_at is None:
            published_at = utcnow()

        article = _store_article(
            db,
            title=title,
            url=url,
            source_name=raw.get("source_name") or raw.get("domain") or source_name,
            published_at=published_at,
            language=raw.get("language"),
            tone=tone,
            query=query,
            raw_payload=raw,
        )
        if article is None:
            continue
        _link(db, market, article, relevance, sentiment_value)
        linked += 1

    db.commit()
    if linked:
        print(f"[news] {market.slug}: {linked} articles linked "
              f"({'gdelt' if used_gdelt else 'rss'})")
    return linked


def settings_tone_scale() -> float:
    from app.config import load_model_config
    return load_model_config()["signal_norms"]["tone_scale"]
