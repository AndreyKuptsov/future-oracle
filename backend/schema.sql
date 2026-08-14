-- Future Oracle DB schema
-- SQLite (PostgreSQL совместимо с минимальными правками типов)

CREATE TABLE IF NOT EXISTS sources (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  type TEXT NOT NULL,
  url TEXT,
  last_fetched_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id INTEGER NOT NULL REFERENCES sources(id),
  fetched_at TIMESTAMP NOT NULL,
  payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS markets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  external_id TEXT UNIQUE NOT NULL,
  event_id TEXT,
  event_slug TEXT,
  question TEXT NOT NULL,
  slug TEXT,
  category TEXT,
  description TEXT,
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'closed')),
  start_at TIMESTAMP,
  end_at TIMESTAMP,
  resolved_at TIMESTAMP,
  resolution TEXT,
  image TEXT,
  volume REAL,
  liquidity REAL,
  spread REAL,
  outcome_prices_json TEXT,
  last_synced_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS market_outcomes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  market_id INTEGER NOT NULL REFERENCES markets(id),
  label TEXT NOT NULL,
  token_id TEXT,
  current_probability REAL
);

CREATE TABLE IF NOT EXISTS market_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  market_id INTEGER NOT NULL REFERENCES markets(id),
  captured_at TIMESTAMP NOT NULL,
  yes_probability REAL NOT NULL,
  no_probability REAL NOT NULL,
  volume REAL,
  liquidity REAL,
  spread REAL
);

CREATE TABLE IF NOT EXISTS price_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  market_id INTEGER NOT NULL REFERENCES markets(id),
  timestamp TIMESTAMP NOT NULL,
  price REAL NOT NULL,
  UNIQUE (market_id, timestamp)
);

CREATE TABLE IF NOT EXISTS news_articles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source TEXT,
  url TEXT UNIQUE,
  title TEXT NOT NULL,
  published_at TIMESTAMP,
  language TEXT,
  tone REAL,
  query TEXT,
  raw_payload TEXT
);

CREATE TABLE IF NOT EXISTS market_news (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  market_id INTEGER NOT NULL REFERENCES markets(id),
  article_id INTEGER NOT NULL REFERENCES news_articles(id),
  relevance_score REAL,
  sentiment_score REAL
);

CREATE TABLE IF NOT EXISTS features (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  market_id INTEGER NOT NULL REFERENCES markets(id),
  created_at TIMESTAMP NOT NULL,
  market_probability REAL,
  market_change_24h REAL,
  market_change_7d REAL,
  price_momentum REAL,
  volatility REAL,
  news_count_24h INTEGER,
  news_count_prev_24h INTEGER,
  news_growth REAL,
  news_sentiment REAL,
  news_momentum REAL,
  spread REAL,
  liquidity REAL,
  data_quality REAL,
  signal_agreement REAL,
  data_freshness REAL
);

CREATE TABLE IF NOT EXISTS predictions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  market_id INTEGER NOT NULL REFERENCES markets(id),
  created_at TIMESTAMP NOT NULL,
  predicted_probability REAL NOT NULL,
  predicted_outcome TEXT NOT NULL,
  confidence REAL NOT NULL,
  risk_level TEXT NOT NULL CHECK (risk_level IN ('low', 'medium', 'high')),
  risk_score REAL NOT NULL,
  risk_factors TEXT,
  model_version TEXT NOT NULL,
  features_snapshot TEXT NOT NULL,
  explanation TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS prediction_results (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  prediction_id INTEGER NOT NULL REFERENCES predictions(id),
  resolved_at TIMESTAMP,
  actual_outcome TEXT NOT NULL,
  is_correct INTEGER NOT NULL,
  brier_score REAL NOT NULL,
  log_loss REAL NOT NULL,
  market_brier REAL
);

CREATE TABLE IF NOT EXISTS backtest_results (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  market_id INTEGER NOT NULL REFERENCES markets(id),
  run_at TIMESTAMP NOT NULL,
  predicted_probability REAL NOT NULL,
  predicted_outcome TEXT NOT NULL,
  actual_outcome TEXT NOT NULL,
  is_correct INTEGER NOT NULL,
  brier_score REAL NOT NULL,
  market_prior REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_raw_records_source ON raw_records(source_id);
CREATE INDEX IF NOT EXISTS idx_markets_status ON markets(status);
CREATE INDEX IF NOT EXISTS idx_markets_category ON markets(category);
CREATE INDEX IF NOT EXISTS idx_outcomes_market ON market_outcomes(market_id);
CREATE INDEX IF NOT EXISTS idx_snapshots_market ON market_snapshots(market_id, captured_at);
CREATE INDEX IF NOT EXISTS idx_price_history_market ON price_history(market_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_market_news_market ON market_news(market_id);
CREATE INDEX IF NOT EXISTS idx_market_news_article ON market_news(article_id);
CREATE INDEX IF NOT EXISTS idx_features_market ON features(market_id);
CREATE INDEX IF NOT EXISTS idx_predictions_market ON predictions(market_id, created_at);
CREATE INDEX IF NOT EXISTS idx_results_prediction ON prediction_results(prediction_id);
CREATE INDEX IF NOT EXISTS idx_backtest_market ON backtest_results(market_id);
