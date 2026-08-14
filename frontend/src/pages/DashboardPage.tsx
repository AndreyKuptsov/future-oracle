import { Link } from "react-router-dom";
import { getMarkets, getPredictions, getStatistics, MarketCard } from "../api/client";
import CalibrationChart from "../components/CalibrationChart";
import ErrorBox from "../components/ErrorBox";
import { RiskBadge } from "../components/Badges";
import Shell from "../components/Shell";
import { PageSkeleton } from "../components/Skeleton";
import { useApi } from "../hooks/useApi";
import { CATEGORY_LABEL, formatDateTime, formatProb, formatUsd } from "../lib/format";

const POLL_MS = 10_000;

function StatCard({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900 p-4">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-2xl font-bold text-slate-100">{value}</div>
      {hint && <div className="mt-0.5 text-[11px] text-slate-500">{hint}</div>}
    </div>
  );
}

function MarketRow({ m }: { m: MarketCard }) {
  return (
    <Link
      to={`/markets/${m.id}`}
      className="flex items-center gap-3 rounded-xl border border-slate-800 bg-slate-900/60 px-3 py-2.5 transition-colors hover:border-slate-600"
    >
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm text-slate-200">{m.question}</div>
        <div className="mt-0.5 text-[11px] text-slate-500">
          {CATEGORY_LABEL[m.category] ?? m.category} · до {formatDateTime(m.end_at)}
        </div>
      </div>
      <div className="text-right">
        <div className="font-mono text-sm font-bold text-indigo-300">{formatProb(m.probability)}</div>
        <div className="text-[11px] text-slate-500">{formatUsd(m.volume)} объём</div>
      </div>
      {m.prediction && (
        <div className="w-24 text-right">
          <div className="font-mono text-sm font-bold text-emerald-400">
            {formatProb(m.prediction.predicted_probability)}
          </div>
          <div className="mt-0.5 flex items-center justify-end gap-1">
            <RiskBadge level={m.prediction.risk_level} />
          </div>
        </div>
      )}
    </Link>
  );
}

export default function DashboardPage() {
  const stats = useApi(getStatistics, { pollMs: POLL_MS });
  const topMarkets = useApi(() => getMarkets({ sort: "volume", limit: 6 }), { pollMs: POLL_MS });
  const latest = useApi(() => getPredictions(8), { pollMs: POLL_MS });

  const statsData = stats.data;
  const backtest = statsData?.backtest;
  const live = statsData?.live;

  return (
    <Shell
      subtitle="Объяснимые прогнозы рынков предсказаний"
      updatedAt={topMarkets.lastUpdatedAt ? new Date(topMarkets.lastUpdatedAt).toISOString() : null}
      pollMs={POLL_MS}
      lastUpdatedAt={topMarkets.lastUpdatedAt}
      onRefresh={topMarkets.refresh}
      refreshing={topMarkets.refreshing}
    >
      {stats.error && !statsData && <ErrorBox message={stats.error} onRetry={stats.refresh} />}
      {topMarkets.loading && !topMarkets.data && <PageSkeleton variant="list" />}

      {statsData && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <StatCard
            label="Рынков с прогнозом"
            value={String(topMarkets.data?.length ?? "—")}
            hint="активные, по объёму торгов"
          />
          <StatCard
            label="Accuracy (бэктест)"
            value={backtest?.count ? `${backtest.accuracy_pct}%` : "—"}
            hint={`${backtest?.count ?? 0} resolved прогнозов`}
          />
          <StatCard
            label="Brier Score (бэктест)"
            value={backtest?.brier_score != null ? backtest.brier_score.toFixed(4) : "—"}
            hint="ниже = лучше (0 — идеально)"
          />
          <StatCard
            label="Accuracy (live)"
            value={live?.count ? `${live.accuracy_pct}%` : "—"}
            hint={`${live?.count ?? 0} resolved`}
          />
        </div>
      )}

      {statsData && backtest && (
        <div className="mt-4 rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <div className="mb-3 flex items-baseline justify-between">
            <h2 className="text-sm font-semibold text-slate-200">Калибровка модели (бэктест)</h2>
            {backtest.baseline && (
              <span className="text-[11px] text-slate-500">
                baseline (рынок) accuracy: {backtest.baseline.accuracy_pct}%
              </span>
            )}
          </div>
          <CalibrationChart stats={backtest} />
        </div>
      )}

      <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-200">Топ рынков по объёму</h2>
            <Link to="/markets" className="text-xs text-indigo-400 hover:text-indigo-300">
              Все рынки →
            </Link>
          </div>
          <div className="flex flex-col gap-1.5">
            {topMarkets.data?.map((m) => <MarketRow key={m.id} m={m} />)}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-200">Последние прогнозы</h2>
            <Link to="/performance" className="text-xs text-indigo-400 hover:text-indigo-300">
              Эффективность →
            </Link>
          </div>
          <div className="flex flex-col gap-1.5">
            {latest.data?.map((p) => (
              <Link
                key={p.id}
                to={`/markets/${p.market?.id}`}
                className="flex items-center gap-3 rounded-xl border border-slate-800 bg-slate-900/60 px-3 py-2.5 transition-colors hover:border-slate-600"
              >
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm text-slate-200">{p.market?.question}</div>
                  <div className="mt-0.5 text-[11px] text-slate-500">{formatDateTime(p.created_at)}</div>
                </div>
                <div className="text-right">
                  <div className="font-mono text-sm font-bold text-emerald-400">
                    {p.predicted_outcome} {formatProb(p.predicted_probability)}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    {p.result
                      ? p.result.is_correct
                        ? "✓ сбылся"
                        : "✗ не сбылся"
                      : "ожидает"}
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </Shell>
  );
}
