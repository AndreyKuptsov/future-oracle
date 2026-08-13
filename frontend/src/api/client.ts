const API_URL = "http://localhost:8000";

export type Direction = "up" | "down";
export type RiskLevel = "low" | "medium" | "high";

export type AssetSummary = {
  asset: string;
  direction: Direction | null;
  confidence: number | null;
  risk_level: RiskLevel | null;
  score: number | null;
  reference_price_usd: number | null;
  updated_at: string | null;
  target_datetime: string | null;
};

export type PredictionArgument = {
  metric: string;
  label: string;
  value: number;
  weight: number;
  contribution: number;
  comment: string;
};

export type NewsItem = {
  title: string;
  link: string;
  score: number;
  comment: string;
  used_llm: boolean;
};

export type PredictionDetail = {
  asset: string;
  direction: Direction;
  confidence: number;
  risk_level: RiskLevel;
  risk_reason: string;
  score: number;
  probability_up: number;
  arguments: PredictionArgument[];
  news: NewsItem[];
  reference_price_usd: number | null;
  created_at: string;
  target_datetime: string;
};

export type HistoryItem = {
  prediction_id: number;
  asset: string;
  direction: Direction;
  confidence: number;
  risk_level: RiskLevel | null;
  score: number | null;
  synthetic: boolean;
  created_at: string;
  target_datetime: string;
  status: "pending" | "correct" | "wrong";
  actual_price_change: number | null;
  error_note: string | null;
};

export type AssetHistory = {
  asset: string;
  accuracy_pct: number | null;
  brier_score: number | null;
  resolved_count: number;
  predictions: HistoryItem[];
};

export async function getAssets(): Promise<AssetSummary[]> {
  const res = await fetch(`${API_URL}/assets`);
  return res.json();
}

export async function getPrediction(asset: string): Promise<PredictionDetail> {
  const res = await fetch(`${API_URL}/assets/${asset}/prediction`);
  return res.json();
}

export async function getHistory(asset: string): Promise<AssetHistory> {
  const res = await fetch(`${API_URL}/assets/${asset}/history`);
  return res.json();
}
