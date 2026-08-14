const API_URL = "/api";

export type RiskLevel = "low" | "medium" | "high";

export type PredictionSummary = {
  id: number;
  predicted_probability: number;
  predicted_outcome: string;
  confidence: number;
  risk_level: RiskLevel;
  created_at: string;
};

export type MarketCard = {
  id: number;
  external_id: string;
  question: string;
  category: string;
  status: string;
  image: string | null;
  start_at: string | null;
  end_at: string | null;
  resolution: string | null;
  probability: number;
  volume: number | null;
  liquidity: number | null;
  spread: number | null;
  prediction: PredictionSummary | null;
};

export type MarketOutcome = {
  label: string;
  token_id: string;
  probability: number;
};

export type ExplanationSignal = {
  key: string;
  label: string;
  value: number;
  weight: number;
  contribution_pp: number;
};

export type ExplanationReason = {
  sign: string;
  text: string;
};

export type Explanation = {
  market_prior: number;
  predicted_probability: number;
  delta_pp: number;
  signals: ExplanationSignal[];
  reasons: ExplanationReason[];
  risk_factors: string[];
  data_used: {
    polymarket: {
      price_points: number;
      snapshots: number;
      liquidity: number;
      spread: number;
    };
    news: {
      articles_24h: number;
      window_hours: number;
      avg_tone: number;
    };
  };
  confidence_parts: Record<string, number>;
};

export type PredictionDetail = {
  id: number;
  created_at: string;
  predicted_probability: number;
  predicted_outcome: string;
  confidence: number;
  risk_level: RiskLevel;
  risk_score: number;
  risk_factors: string[];
  model_version: string;
  explanation: Explanation;
};

export type MarketDetail = MarketCard & {
  outcomes: MarketOutcome[];
  description: string | null;
  probability_current: number | null;
  prediction: PredictionDetail | null;
};

export type PricePoint = { t: string; price: number };
export type SnapshotPoint = {
  t: string;
  yes_probability: number;
  volume: number | null;
  liquidity: number | null;
  spread: number | null;
};

export type MarketHistory = {
  market_id: number;
  snapshots: SnapshotPoint[];
  price_history: PricePoint[];
};

export type MarketNewsItem = {
  title: string;
  url: string;
  source: string | null;
  published_at: string | null;
  language: string | null;
  tone: number | null;
  sentiment: number | null;
  relevance: number;
};

export type MarketRef = {
  id: number;
  question: string;
  category: string;
  end_at: string | null;
  resolution: string | null;
};

export type PredictionListItem = {
  id: number;
  market: MarketRef | null;
  created_at: string;
  predicted_probability: number;
  predicted_outcome: string;
  confidence: number;
  risk_level: RiskLevel;
  result: {
    actual_outcome: string;
    is_correct: boolean;
    brier_score: number;
  } | null;
};

export type PredictionResultDetail = {
  actual_outcome: string;
  is_correct: boolean;
  brier_score: number;
  log_loss: number;
  market_brier: number;
  resolved_at: string | null;
};

export type PredictionDetailFull = {
  id: number;
  market: MarketRef | null;
  created_at: string;
  predicted_probability: number;
  predicted_outcome: string;
  confidence: number;
  risk_level: RiskLevel;
  risk_score: number;
  risk_factors: string[];
  model_version: string;
  explanation: Explanation;
  features_snapshot: Record<string, number>;
  result: PredictionResultDetail | null;
};

export type StatsBlock = {
  type: "live" | "backtest";
  count: number;
  accuracy_pct?: number;
  brier_score?: number;
  log_loss?: number | null;
  calibration: {
    bin: number;
    range: string;
    count: number;
    mean_probability: number;
    actual_frequency: number;
  }[];
  baseline: {
    count: number;
    accuracy_pct: number;
    brier_score: number;
  } | null;
};

export type Statistics = {
  live: StatsBlock;
  backtest: StatsBlock;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error((body && body.detail) || `HTTP ${res.status} ${res.statusText}`);
  }
  return res.json();
}

export function getMarkets(
  params: { category?: string; min_probability?: number; max_probability?: number; sort?: string; limit?: number } = {},
): Promise<MarketCard[]> {
  const qs = new URLSearchParams();
  if (params.category) qs.set("category", params.category);
  if (params.min_probability != null) qs.set("min_probability", String(params.min_probability));
  if (params.max_probability != null) qs.set("max_probability", String(params.max_probability));
  if (params.sort) qs.set("sort", params.sort);
  if (params.limit) qs.set("limit", String(params.limit));
  const q = qs.toString();
  return request(`/markets${q ? `?${q}` : ""}`);
}

export function getMarket(id: number): Promise<MarketDetail> {
  return request(`/markets/${id}`);
}

export function getMarketHistory(id: number): Promise<MarketHistory> {
  return request(`/markets/${id}/history`);
}

export function getMarketNews(id: number): Promise<MarketNewsItem[]> {
  return request(`/markets/${id}/news`);
}

export function getPredictions(limit = 30): Promise<PredictionListItem[]> {
  return request(`/predictions?limit=${limit}`);
}

export function getPrediction(id: number): Promise<PredictionDetailFull> {
  return request(`/predictions/${id}`);
}

export function getStatistics(): Promise<Statistics> {
  return request("/statistics");
}
