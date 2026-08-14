import { Link } from "react-router-dom";
import { getPredictions, getStatistics } from "../api/client";
import CalibrationChart from "../components/CalibrationChart";
import ErrorBox from "../components/ErrorBox";
import Shell from "../components/Shell";
import { PageSkeleton } from "../components/Skeleton";
import { useApi } from "../hooks/useApi";
import { formatDateTime, formatProb } from "../lib/format";

const POLL_MS = 10_000;

function Metric({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900 p-4">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-2xl font-bold text-slate-100">{value}</div>
      {sub && <div className="mt-0.5 text-[11px] text-slate-500">{sub}</div>}
    </div>
  );
}

export default function PerformancePage() {
  const stats = useApi(getStatistics, { pollMs: POLL_MS });
  const preds = useApi(() => getPredictions(100), { pollMs: POLL_MS });

  const { live, backtest } = stats.data ?? {};

  return (
    <Shell
      subtitle="Качество модели и калибровка"
      updatedAt={stats.lastUpdatedAt ? new Date(stats.lastUpdatedAt).toISOString() : null}
      pollMs={POLL_MS}
      lastUpdatedAt={stats.lastUpdatedAt}
      onRefresh={stats.refresh}
      refreshing={stats.refreshing}
    >
      {stats.error && !stats.data && <ErrorBox message={stats.error} onRetry={stats.refresh} />}
      {stats.loading && !stats.data && <PageSkeleton variant="history" />}

      {stats.data && (
        <>
          {/* Бэктест */}
          <section className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <h2 className="mb-4 text-sm font-semibold text-slate-200">
              Бэктест по закрытым рынкам
            </h2>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Metric label="Прогнозов" value={String(backtest?.count ?? 0)} />
              <Metric
                label="Accuracy"
                value={backtest?.count ? `${backtest.accuracy_pct}%` : "—"}
                sub={backtest?.baseline ? `baseline: ${backtest.baseline.accuracy_pct}%` : undefined}
              />
              <Metric
                label="Brier Score"
                value={backtest?.brier_score != null ? backtest.brier_score.toFixed(4) : "—"}
                sub={backtest?.baseline ? `baseline: ${backtest.baseline.brier_score.toFixed(4)}` : undefined}
              />
              <Metric
                label="Log Loss"
                value={backtest?.log_loss != null ? backtest.log_loss.toFixed(4) : "—"}
                sub="ниже = лучше"
              />
            </div>
            <div className="mt-5">
              <div className="mb-2 text-xs uppercase tracking-wide text-slate-500">Калибровка</div>
              <CalibrationChart stats={backtest!} />
            </div>
          </section>

          {/* Live */}
          <section className="mt-4 rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <h2 className="mb-4 text-sm font-semibold text-slate-200">
              Живые прогнозы (resolve)
            </h2>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Metric label="Resolved" value={String(live?.count ?? 0)} />
              <Metric label="Accuracy" value={live?.count ? `${live.accuracy_pct}%` : "—"} />
              <Metric
                label="Brier Score"
                value={live?.brier_score != null ? live.brier_score.toFixed(4) : "—"}
              />
              <Metric
                label="Log Loss"
                value={live?.log_loss != null ? live.log_loss.toFixed(4) : "—"}
              />
            </div>
          </section>

          {/* История прогнозов */}
          <section className="mt-4 rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <h2 className="mb-3 text-sm font-semibold text-slate-200">История прогнозов</h2>
            {preds.data && preds.data.length === 0 && (
              <div className="py-4 text-sm text-slate-500">Прогнозов пока нет</div>
            )}
            <div className="flex flex-col gap-1.5">
              {preds.data?.map((p) => (
                <Link
                  key={p.id}
                  to={p.market ? `/markets/${p.market.id}` : "#"}
                  className="flex items-center gap-3 rounded-xl border border-slate-800 bg-slate-950/40 px-3 py-2.5 transition-colors hover:border-slate-600"
                >
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm text-slate-200">{p.market?.question}</div>
                    <div className="mt-0.5 text-[11px] text-slate-500">
                      {formatDateTime(p.created_at)} · уверенность {p.confidence.toFixed(0)}%
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="font-mono text-sm font-bold text-emerald-400">
                      {p.predicted_outcome} {formatProb(p.predicted_probability)}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {p.result
                        ? p.result.is_correct
                          ? `✓ сбылся (brier ${p.result.brier_score.toFixed(3)})`
                          : `✗ ${p.result.actual_outcome} (brier ${p.result.brier_score.toFixed(3)})`
                        : "ожидает"}
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          </section>
        </>
      )}
    </Shell>
  );
}
