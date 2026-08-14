import { useState } from "react";
import { Link } from "react-router-dom";
import { getMarkets, MarketCard } from "../api/client";
import ErrorBox from "../components/ErrorBox";
import { RiskBadge } from "../components/Badges";
import Shell from "../components/Shell";
import { PageSkeleton } from "../components/Skeleton";
import { useApi } from "../hooks/useApi";
import { CATEGORY_LABEL, formatDateTime, formatProb, formatUsd } from "../lib/format";

const POLL_MS = 10_000;

const CATEGORIES = ["Все", "Politics", "Crypto", "Sports", "Other"] as const;
const SORTS = [
  { key: "volume", label: "По объёму" },
  { key: "probability", label: "По вероятности" },
  { key: "end_at", label: "По дате закрытия" },
] as const;

function MarketCardView({ m }: { m: MarketCard }) {
  const marketPct = m.probability * 100;
  const predictedPct = m.prediction?.predicted_probability ?? m.probability;
  const delta = predictedPct - marketPct;

  return (
    <Link
      to={`/markets/${m.id}`}
      className="flex flex-col gap-3 rounded-2xl border border-slate-800 bg-slate-900 p-5 transition-colors hover:border-slate-600"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="rounded-full border border-slate-700 bg-slate-800 px-2 py-0.5 text-[11px] text-slate-400">
          {CATEGORY_LABEL[m.category] ?? m.category}
        </span>
        {m.prediction && <RiskBadge level={m.prediction.risk_level} />}
      </div>

      <div className="min-h-12 text-sm font-medium leading-snug text-slate-200">{m.question}</div>

      <div className="rounded-xl border border-slate-800 bg-slate-950/50 px-3 py-2.5">
        <div className="mb-1 flex items-center justify-between text-[11px] text-slate-500">
          <span>Рынок</span>
          <span className="font-mono font-semibold text-slate-300">{formatProb(m.probability)}</span>
        </div>
        <div className="relative h-2 overflow-hidden rounded-full bg-slate-800">
          <div
            className="h-full rounded-full bg-indigo-500/70 transition-all duration-700"
            style={{ width: `${Math.max(2, marketPct)}%` }}
          />
          <div
            className="absolute top-1/2 h-3 w-1 -translate-y-1/2 rounded bg-emerald-400 shadow"
            style={{ left: `calc(${Math.min(99, predictedPct)}% - 1px)` }}
            title="прогноз"
          />
        </div>
        <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500">
          <span>
            Прогноз{" "}
            <span className="font-mono font-bold text-emerald-400">
              {m.prediction?.predicted_outcome} {formatProb(m.prediction?.predicted_probability)}
            </span>
          </span>
          <span className={`font-mono ${delta >= 0 ? "text-green-400/80" : "text-red-400/80"}`}>
            {delta >= 0 ? "+" : ""}
            {delta.toFixed(1)} п.п.
          </span>
        </div>
      </div>

      <div className="mt-auto flex items-center justify-between text-[11px] text-slate-500">
        <span>{formatUsd(m.volume)} объём · {formatUsd(m.liquidity)} ликв.</span>
        <span>до {formatDateTime(m.end_at)}</span>
      </div>
    </Link>
  );
}

export default function MarketsPage() {
  const [category, setCategory] = useState<(typeof CATEGORIES)[number]>("Все");
  const [sort, setSort] = useState<(typeof SORTS)[number]["key"]>("volume");

  const { data, loading, refreshing, error, refresh, lastUpdatedAt } = useApi(
    () => getMarkets({ sort, ...(category === "Все" ? {} : { category }) }),
    { pollMs: POLL_MS, resetKey: `${category}:${sort}` },
  );

  return (
    <Shell
      subtitle="Активные рынки Polymarket"
      updatedAt={lastUpdatedAt ? new Date(lastUpdatedAt).toISOString() : null}
      pollMs={POLL_MS}
      lastUpdatedAt={lastUpdatedAt}
      onRefresh={refresh}
      refreshing={refreshing}
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => setCategory(c)}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                category === c ? "bg-slate-800 text-white" : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {CATEGORY_LABEL[c] ?? c}
            </button>
          ))}
        </div>
        <select
          value={sort}
          onChange={(e) => setSort(e.target.value as (typeof SORTS)[number]["key"])}
          className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-slate-300"
        >
          {SORTS.map((s) => (
            <option key={s.key} value={s.key}>
              {s.label}
            </option>
          ))}
        </select>
      </div>

      {loading && !data && <PageSkeleton variant="list" />}
      {error && !data && <ErrorBox message={error} onRetry={refresh} />}
      {error && data && (
        <div className="mb-4 rounded-lg border border-amber-500/20 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/80">
          Не удалось обновить: {error}. Показываю последние данные.
        </div>
      )}

      {data && data.length === 0 && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-8 text-center text-sm text-slate-500">
          Нет рынков. Запусти pipeline: <code className="text-indigo-300">POST /admin/sync</code>
        </div>
      )}

      {data && data.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {data.map((m) => (
            <MarketCardView key={m.id} m={m} />
          ))}
        </div>
      )}
    </Shell>
  );
}
