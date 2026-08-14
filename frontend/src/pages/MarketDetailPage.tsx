import { Link, useParams } from "react-router-dom";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getMarket, getMarketHistory, getMarketNews } from "../api/client";
import ErrorBox from "../components/ErrorBox";
import ProbabilityBar from "../components/ProbabilityBar";
import SignalsPanel from "../components/SignalsPanel";
import Shell from "../components/Shell";
import { Skeleton } from "../components/Skeleton";
import { useApi } from "../hooks/useApi";
import {
  CATEGORY_LABEL,
  formatAge,
  formatDateTime,
  formatProb,
  formatUsd,
} from "../lib/format";
import { RiskBadge } from "../components/Badges";

const POLL_MS = 10_000;

export default function MarketDetailPage() {
  const { id } = useParams();
  const marketId = Number(id);

  const market = useApi(() => getMarket(marketId), { pollMs: POLL_MS, resetKey: marketId });
  const history = useApi(() => getMarketHistory(marketId), { pollMs: POLL_MS, resetKey: marketId });
  const news = useApi(() => getMarketNews(marketId), { pollMs: POLL_MS, resetKey: marketId });

  const m = market.data;
  const pred = m?.prediction;

  const chartData = (history.data?.price_history ?? [])
    .filter((p) => p.price > 0)
    .map((p) => ({ t: new Date(p.t).getTime(), price: p.price }));

  const firstLabel = m?.outcomes[0]?.label ?? "Yes";
  const secondLabel = m?.outcomes[1]?.label ?? "No";

  return (
    <Shell
      subtitle="Рынок и объяснение прогноза"
      updatedAt={market.lastUpdatedAt ? new Date(market.lastUpdatedAt).toISOString() : null}
      pollMs={POLL_MS}
      lastUpdatedAt={market.lastUpdatedAt}
      onRefresh={market.refresh}
      refreshing={market.refreshing}
    >
      <Link to="/markets" className="text-xs text-indigo-400 hover:text-indigo-300">
        ← Все рынки
      </Link>

      {market.error && !m && <ErrorBox message={market.error} onRetry={market.refresh} />}

      {market.loading && !m && (
        <div className="mt-4 flex flex-col gap-5">
          <Skeleton className="h-40 rounded-2xl" />
          <Skeleton className="h-64 rounded-2xl" />
          <Skeleton className="h-40 rounded-2xl" />
        </div>
      )}

      {m && (
        <div className="mt-3 flex flex-col gap-4">
          {/* Карточка рынка */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex min-w-0 items-start gap-3">
                {m.image && (
                  <img
                    src={m.image}
                    alt=""
                    className="h-14 w-14 shrink-0 rounded-xl border border-slate-800 bg-slate-800 object-cover"
                  />
                )}
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full border border-slate-700 bg-slate-800 px-2 py-0.5 text-[11px] text-slate-400">
                      {CATEGORY_LABEL[m.category] ?? m.category}
                    </span>
                    <span className="rounded-full border border-slate-700 px-2 py-0.5 text-[11px] text-slate-500">
                      {m.status === "active" ? "активен" : "закрыт"}
                    </span>
                    {m.resolution && (
                      <span className="rounded-full border border-green-500/30 bg-green-500/10 px-2 py-0.5 text-[11px] text-green-400">
                        resolved: {m.resolution}
                      </span>
                    )}
                  </div>
                  <h1 className="mt-1.5 text-lg font-bold leading-snug text-slate-100 sm:text-xl">
                    {m.question}
                  </h1>
                  <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-500">
                    <span>до {formatDateTime(m.end_at)}</span>
                    <span>{formatUsd(m.volume)} объём</span>
                    <span>{formatUsd(m.liquidity)} ликвидность</span>
                    {m.spread != null && <span>спред {m.spread.toFixed(3)}</span>}
                  </div>
                </div>
              </div>
              {pred && <RiskBadge level={pred.risk_level} />}
            </div>
          </div>

          {/* Прогноз */}
          {pred ? (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-5">
              <div className="flex flex-col gap-4 rounded-2xl border border-slate-800 bg-slate-900 p-5 lg:col-span-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-200">
                    Прогноз: {pred.predicted_outcome}
                  </h2>
                  <span className="font-mono text-xs text-slate-500">
                    {pred.model_version} · {formatDateTime(pred.created_at)}
                  </span>
                </div>

                <div className="flex items-center gap-6">
                  <div className="text-4xl font-black tracking-tight text-emerald-400">
                    {formatProb(pred.predicted_probability, 0)}
                  </div>
                  <div className="text-sm text-slate-400">
                    <div>
                      Уверенность:{" "}
                      <span className="font-semibold text-slate-200">{pred.confidence.toFixed(0)}%</span>
                    </div>
                    <div className="mt-0.5 text-slate-500">
                      {pred.risk_level === "low"
                        ? "низкий риск"
                        : pred.risk_level === "medium"
                          ? "средний риск"
                          : "высокий риск"}{" "}
                      (риск {pred.risk_score.toFixed(0)}%)
                    </div>
                  </div>
                </div>

                <ProbabilityBar
                  market={m.probability}
                  predicted={pred.predicted_probability}
                  firstLabel={firstLabel}
                  secondLabel={secondLabel}
                />

                <div className="flex h-2.5 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className={`h-full ${pred.confidence >= 60 ? "bg-emerald-400" : pred.confidence >= 40 ? "bg-amber-400" : "bg-red-400"}`}
                    style={{ width: `${Math.min(100, pred.confidence)}%` }}
                  />
                </div>
                <div className="text-[11px] text-slate-500">
                  Уверенность — это не вероятность исхода, а оценка надёжности сигналов
                </div>
              </div>

              <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5 lg:col-span-2">
                <SignalsPanel explanation={pred.explanation} />
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border border-slate-800 bg-slate-900 p-6 text-sm text-slate-500">
              Нет прогноза по этому рынку — запусти <code className="text-indigo-300">POST /admin/sync</code>
            </div>
          )}

          {/* История цен */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <h2 className="mb-3 text-sm font-semibold text-slate-200">История цены (CLOB)</h2>
            {chartData.length > 1 ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis
                      dataKey="t"
                      type="number"
                      scale="time"
                      domain={["dataMin", "dataMax"]}
                      tickFormatter={(t: number) =>
                        new Date(t).toLocaleDateString("ru-RU", { day: "2-digit", month: "2-digit" })
                      }
                      tick={{ fill: "#64748b", fontSize: 11 }}
                    />
                    <YAxis
                      domain={[0, 1]}
                      tickFormatter={(v: number) => `${(v * 100).toFixed(0)}%`}
                      tick={{ fill: "#64748b", fontSize: 11 }}
                    />
                    <Tooltip
                      labelFormatter={(t: number) => formatDateTime(new Date(t).toISOString())}
                      formatter={(v: number) => [`${Number(v).toFixed(1)}%`, "цена YES"]}
                      contentStyle={{
                        backgroundColor: "#0f172a",
                        border: "1px solid #334155",
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                      labelStyle={{ color: "#e2e8f0" }}
                    />
                    <Line
                      type="monotone"
                      dataKey="price"
                      stroke="#818cf8"
                      strokeWidth={2}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="py-8 text-center text-sm text-slate-500">История цен пока пуста</div>
            )}
          </div>

          {/* Новости */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900 p-5">
            <h2 className="mb-3 text-sm font-semibold text-slate-200">
              Релевантные новости{" "}
              <span className="text-slate-500">({news.data?.length ?? 0})</span>
            </h2>
            {news.data && news.data.length > 0 ? (
              <ul className="flex flex-col gap-2">
                {news.data.map((n) => (
                  <li key={n.url}>
                    <a
                      href={n.url}
                      target="_blank"
                      rel="noreferrer"
                      className="flex items-start gap-3 rounded-xl border border-slate-800 bg-slate-950/40 px-3 py-2.5 transition-colors hover:border-slate-600"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="text-sm text-slate-200">{n.title}</div>
                        <div className="mt-0.5 text-[11px] text-slate-500">
                          {n.source} · {formatAge(n.published_at)}
                        </div>
                      </div>
                      {n.sentiment != null && (
                        <span
                          className={`shrink-0 font-mono text-xs font-bold ${
                            n.sentiment >= 0 ? "text-green-400" : "text-red-400"
                          }`}
                        >
                          {n.sentiment >= 0 ? "+" : ""}
                          {(n.sentiment * 10).toFixed(1)}
                        </span>
                      )}
                    </a>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="py-4 text-sm text-slate-500">Новостей пока нет</div>
            )}
          </div>
        </div>
      )}
    </Shell>
  );
}
