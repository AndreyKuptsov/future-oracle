-- Future Oracle DB schema
-- SQLite (совместимо с PostgreSQL с минимальными правками типов)

CREATE TABLE IF NOT EXISTS sources (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  type TEXT NOT NULL CHECK (type IN ('price_api', 'news_rss', 'index')),
  url TEXT,
  last_fetched_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS raw_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id INTEGER NOT NULL REFERENCES sources(id),
  fetched_at TIMESTAMP NOT NULL,
  payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS normalized_metrics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset TEXT NOT NULL,
  metric_type TEXT NOT NULL CHECK (
    metric_type IN ('price_change_24h', 'volume_change_24h', 'news_sentiment', 'fear_greed_norm')
  ),
  value REAL NOT NULL,
  source_record_id INTEGER REFERENCES raw_records(id),
  computed_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS predictions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset TEXT NOT NULL,
  direction TEXT NOT NULL CHECK (direction IN ('up', 'down')),
  confidence REAL NOT NULL CHECK (confidence >= 0 AND confidence <= 100),
  risk_level TEXT NOT NULL CHECK (risk_level IN ('low', 'medium', 'high')),
  risk_reason TEXT NOT NULL,
  arguments_json TEXT NOT NULL,
  created_at TIMESTAMP NOT NULL,
  target_datetime TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS prediction_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  prediction_id INTEGER NOT NULL REFERENCES predictions(id),
  status TEXT NOT NULL CHECK (status IN ('pending', 'correct', 'wrong')),
  actual_price_change REAL,
  resolved_at TIMESTAMP,
  error_note TEXT
);

-- разбор новости для актива (score + человекочитаемое объяснение от LLM)
CREATE TABLE IF NOT EXISTS news_analyses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset TEXT NOT NULL,
  source_id INTEGER REFERENCES sources(id),
  article_title TEXT NOT NULL,
  article_link TEXT,
  sentiment REAL NOT NULL,
  comment TEXT,
  used_llm INTEGER NOT NULL DEFAULT 0,
  computed_at TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_raw_records_source ON raw_records(source_id);
CREATE INDEX IF NOT EXISTS idx_metrics_asset ON normalized_metrics(asset, metric_type);
CREATE INDEX IF NOT EXISTS idx_predictions_asset ON predictions(asset, created_at);
CREATE INDEX IF NOT EXISTS idx_history_prediction ON prediction_history(prediction_id);
CREATE INDEX IF NOT EXISTS idx_news_analyses_asset ON news_analyses(asset, computed_at);
