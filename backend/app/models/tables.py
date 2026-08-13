"""
ORM-модели. Один-в-один соответствуют backend/schema.sql — если меняешь одно,
обнови и второе (или сгенерируй schema.sql из моделей, если решишь использовать Alembic).
"""
from sqlalchemy import Column, Integer, String, Float, Text, TIMESTAMP, ForeignKey
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Source(Base):
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)  # price_api / news_rss / index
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


class NormalizedMetric(Base):
    __tablename__ = "normalized_metrics"

    id = Column(Integer, primary_key=True)
    asset = Column(String, nullable=False)
    metric_type = Column(String, nullable=False)
    value = Column(Float, nullable=False)
    source_record_id = Column(Integer, ForeignKey("raw_records.id"))
    computed_at = Column(TIMESTAMP, nullable=False)


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True)
    asset = Column(String, nullable=False)
    direction = Column(String, nullable=False)  # up / down
    confidence = Column(Float, nullable=False)
    risk_level = Column(String, nullable=False)  # low / medium / high
    risk_reason = Column(Text, nullable=False)
    arguments_json = Column(Text, nullable=False)
    created_at = Column(TIMESTAMP, nullable=False)
    target_datetime = Column(TIMESTAMP, nullable=False)

    history = relationship("PredictionHistory", back_populates="prediction")


class PredictionHistory(Base):
    __tablename__ = "prediction_history"

    id = Column(Integer, primary_key=True)
    prediction_id = Column(Integer, ForeignKey("predictions.id"), nullable=False)
    status = Column(String, nullable=False)  # pending / correct / wrong
    actual_price_change = Column(Float)
    resolved_at = Column(TIMESTAMP)
    error_note = Column(Text)

    prediction = relationship("Prediction", back_populates="history")


class NewsAnalysis(Base):
    __tablename__ = "news_analyses"

    id = Column(Integer, primary_key=True)
    asset = Column(String, nullable=False)
    source_id = Column(Integer, ForeignKey("sources.id"))
    article_title = Column(String, nullable=False)
    article_link = Column(String)
    sentiment = Column(Float, nullable=False)
    comment = Column(Text)
    used_llm = Column(Integer, nullable=False, default=0)
    computed_at = Column(TIMESTAMP, nullable=False)
