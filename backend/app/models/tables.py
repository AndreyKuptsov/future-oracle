"""
ORM-модели. Один-в-один соответствуют backend/schema.sql — если меняешь одно,
обнови и второе (или сгенерируй schema.sql из моделей через Alembic).
"""
from sqlalchemy import Column, Integer, String, Float, Text, TIMESTAMP, ForeignKey
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Source(Base):
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)
    url = Column(String)
    last_fetched_at = Column(TIMESTAMP)

    raw_records = relationship("RawRecord", back_populates="source")


class RawRecord(Base):
    __tablename__ = "raw_records"

    id = Column(Integer, primary_key=True)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    fetched_at = Column(TIMESTAMP, nullable=False)
    payload_json = Column(Text, nullable=False)

    source = relationship("Source", back_populates="raw_records")


class Market(Base):
    __tablename__ = "markets"

    id = Column(Integer, primary_key=True)
    external_id = Column(String, unique=True, nullable=False)
    event_id = Column(String)
    event_slug = Column(String)
    question = Column(String, nullable=False)
    slug = Column(String)
    category = Column(String)
    description = Column(Text)
    status = Column(String, nullable=False, default="active")
    start_at = Column(TIMESTAMP)
    end_at = Column(TIMESTAMP)
    resolved_at = Column(TIMESTAMP)
    resolution = Column(String)
    image = Column(String)
    volume = Column(Float)
    liquidity = Column(Float)
    spread = Column(Float)
    outcome_prices_json = Column(Text)
    last_synced_at = Column(TIMESTAMP)

    outcomes = relationship("MarketOutcome", back_populates="market", cascade="all, delete-orphan")
    snapshots = relationship("MarketSnapshot", back_populates="market", cascade="all, delete-orphan")
    price_points = relationship("PricePoint", back_populates="market", cascade="all, delete-orphan")
    news_links = relationship("MarketNews", back_populates="market", cascade="all, delete-orphan")
    features = relationship("Feature", back_populates="market", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="market", cascade="all, delete-orphan")


class MarketOutcome(Base):
    __tablename__ = "market_outcomes"

    id = Column(Integer, primary_key=True)
    market_id = Column(Integer, ForeignKey("markets.id"), nullable=False)
    label = Column(String, nullable=False)
    token_id = Column(String)
    current_probability = Column(Float)

    market = relationship("Market", back_populates="outcomes")


class MarketSnapshot(Base):
    __tablename__ = "market_snapshots"

    id = Column(Integer, primary_key=True)
    market_id = Column(Integer, ForeignKey("markets.id"), nullable=False)
    captured_at = Column(TIMESTAMP, nullable=False)
    yes_probability = Column(Float, nullable=False)
    no_probability = Column(Float, nullable=False)
    volume = Column(Float)
    liquidity = Column(Float)
    spread = Column(Float)

    market = relationship("Market", back_populates="snapshots")


class PricePoint(Base):
    __tablename__ = "price_history"

    id = Column(Integer, primary_key=True)
    market_id = Column(Integer, ForeignKey("markets.id"), nullable=False)
    timestamp = Column(TIMESTAMP, nullable=False)
    price = Column(Float, nullable=False)

    market = relationship("Market", back_populates="price_points")


class NewsArticle(Base):
    __tablename__ = "news_articles"

    id = Column(Integer, primary_key=True)
    source = Column(String)
    url = Column(String, unique=True)
    title = Column(String, nullable=False)
    published_at = Column(TIMESTAMP)
    language = Column(String)
    tone = Column(Float)
    query = Column(String)
    raw_payload = Column(Text)

    market_links = relationship("MarketNews", back_populates="article")


class MarketNews(Base):
    __tablename__ = "market_news"

    id = Column(Integer, primary_key=True)
    market_id = Column(Integer, ForeignKey("markets.id"), nullable=False)
    article_id = Column(Integer, ForeignKey("news_articles.id"), nullable=False)
    relevance_score = Column(Float)
    sentiment_score = Column(Float)

    market = relationship("Market", back_populates="news_links")
    article = relationship("NewsArticle", back_populates="market_links")


class Feature(Base):
    __tablename__ = "features"

    id = Column(Integer, primary_key=True)
    market_id = Column(Integer, ForeignKey("markets.id"), nullable=False)
    created_at = Column(TIMESTAMP, nullable=False)
    market_probability = Column(Float)
    market_change_24h = Column(Float)
    market_change_7d = Column(Float)
    price_momentum = Column(Float)
    volatility = Column(Float)
    news_count_24h = Column(Integer)
    news_count_prev_24h = Column(Integer)
    news_growth = Column(Float)
    news_sentiment = Column(Float)
    news_momentum = Column(Float)
    spread = Column(Float)
    liquidity = Column(Float)
    data_quality = Column(Float)
    signal_agreement = Column(Float)
    data_freshness = Column(Float)

    market = relationship("Market", back_populates="features")


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True)
    market_id = Column(Integer, ForeignKey("markets.id"), nullable=False)
    created_at = Column(TIMESTAMP, nullable=False)
    predicted_probability = Column(Float, nullable=False)
    predicted_outcome = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    risk_level = Column(String, nullable=False)
    risk_score = Column(Float, nullable=False)
    risk_factors = Column(Text)
    model_version = Column(String, nullable=False)
    features_snapshot = Column(Text, nullable=False)
    explanation = Column(Text, nullable=False)

    market = relationship("Market", back_populates="predictions")
    result = relationship("PredictionResult", back_populates="prediction", uselist=False)


class PredictionResult(Base):
    __tablename__ = "prediction_results"

    id = Column(Integer, primary_key=True)
    prediction_id = Column(Integer, ForeignKey("predictions.id"), nullable=False)
    resolved_at = Column(TIMESTAMP)
    actual_outcome = Column(String, nullable=False)
    is_correct = Column(Integer, nullable=False)
    brier_score = Column(Float, nullable=False)
    log_loss = Column(Float, nullable=False)
    market_brier = Column(Float)

    prediction = relationship("Prediction", back_populates="result")


class BacktestResult(Base):
    __tablename__ = "backtest_results"

    id = Column(Integer, primary_key=True)
    market_id = Column(Integer, ForeignKey("markets.id"), nullable=False)
    run_at = Column(TIMESTAMP, nullable=False)
    predicted_probability = Column(Float, nullable=False)
    predicted_outcome = Column(String, nullable=False)
    actual_outcome = Column(String, nullable=False)
    is_correct = Column(Integer, nullable=False)
    brier_score = Column(Float, nullable=False)
    market_prior = Column(Float, nullable=False)
