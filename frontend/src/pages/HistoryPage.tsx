import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getHistory, AssetHistory } from "../api/client";
import { StatusBadge } from "../components/Badges";
import { formatDateTime, formatPct, formatScore, STATUS_LABEL } from "../lib/format";

export default function HistoryPage() {
  const { asset } = useParams<{ asset: string }>();
  const [data, setData] = useState<AssetHistory | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!asset) return;
    setLoading(true);
    setError(null);
    getHistory(asset)
      .then(setData)
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [asset]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/60 sticky top-0 z-10">
        <div className="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Link to="/" className="text-slate-400 hover:text-slate-200 text-sm">
              ← Все активы
            </Link>
            <span className="text-slate-600">/</span>
            <span className="font-bold">{asset}</span>
            <span className="text-slate-500 text-sm">· история прогнозов</span>
          </div>
          <Link
            to={`/asset/${asset}`}
            className="text-sm text-slate-400 hover:text-slate-200"
          >
            Текущий прогноз →
          </Link>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-6 py-8">
        {loading && <p className="text-slate-400">Загрузка…</p>}
        {error && (
          <div className="bg-red-500/10 border border-red-500/30 text-red-300 rounded-lg p-4 text-sm">
            {error}
          </div>
        )}

        {data && (
          <>
            <div className="grid grid-cols-3 gap-3 mb-6">
              <div className="bg-slate-900 rounded-2xl border border-slate-800 px-4 py-4 text-center">
                <div className="text-[11px] text-slate-500 uppercase tracking-wide">Точность</div>
                <div className="mt-1 text-2xl font-bold text-green-400">
                  {data.accuracy_pct != null ? `${data.accuracy_pct}%` : "—"}
                </div>
              </div>
              <div className="bg-slate-900 rounded-2xl border border-slate-800 px-4 py-4 text-center">
                <div className="text-[11px] text-slate-500 uppercase tracking-wide">Brier score</div>
                <div className="mt-1 text-2xl font-bold font-mono text-amber-400">
                  {data.brier_score != null ? data.brier_score.toFixed(3) : "—"}
                </div>
              </div>
              <div className="bg-slate-900 rounded-2xl border border-slate-800 px-4 py-4 text-center">
                <div className="text-[11px] text-slate-500 uppercase tracking-wide">Проверено</div>
                <div className="mt-1 text-2xl font-bold">{data.resolved_count}</div>
              </div>
            </div>

            {data.predictions.length >= 2 && (
              <div className="bg-slate-900 rounded-2xl border border-slate-800 p-5 mb-6">
                <div className="text-sm font-semibold mb-4">Динамика score прогнозов</div>
                <ResponsiveContainer width="100%" height={220}>
                  <AreaChart
                    data={[...data.predictions].reverse().map((p) => ({
                      ts: new Date(p.created_at).getTime(),
                      score: p.score ?? 0,
                      status: p.status,
                      prediction_id: p.prediction_id,
                    }))}
                  >
                    <defs>
                      <linearGradient id="scoreGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#818cf8" stopOpacity={0.35} />
                        <stop offset="100%" stopColor="#818cf8" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
                    <XAxis
                      dataKey="ts"
                      type="number"
                      scale="time"
                      domain={["dataMin", "dataMax"]}
                      tickFormatter={(v) => new Date(v).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}
                      stroke="#475569"
                      tick={{ fontSize: 11 }}
                    />
                    <YAxis
                      stroke="#475569"
                      tick={{ fontSize: 11 }}
                      tickFormatter={(v) => v.toFixed(1)}
                      width={40}
                      domain={["auto", "auto"]}
                    />
                    <Tooltip content={<ScoreTooltip />} />
                    <ReferenceLine y={0} stroke="#475569" strokeDasharray="4 4" />
                    <Area type="monotone" dataKey="score" stroke="#818cf8" strokeWidth={2} fill="url(#scoreGrad)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}

            {data.predictions.length === 0 && (
              <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 text-sm text-slate-500">
                Прогнозов ещё нет — запусти pipeline (POST /internal/run-pipeline).
              </div>
            )}

            {data.predictions.some((p) => p.synthetic) && (
              <div className="bg-amber-500/5 border border-amber-500/20 rounded-lg px-4 py-3 text-xs text-amber-200/80 mb-4 leading-relaxed">
                Часть записей помечена «демо-сид»: synthetic-прогнозы из
                <span className="font-mono"> backend/scripts/seed_demo_history.py</span> для наглядной проверки
                механизма correct/wrong. Фактическое изменение цены для них реально считается resolve-шагом
                по текущей цене CoinGecko — только сами прогнозы вымышленные.
              </div>
            )}

            {data.resolved_count === 0 && data.predictions.length > 0 && (
              <div className="bg-slate-800/50 border border-slate-700 rounded-lg px-4 py-3 text-xs text-slate-400 mb-4">
                Точность появится автоматически, когда срок прогноза истечёт: система сравнит
                предсказанное направление с реальным изменением цены (resolve-шаг пайплайна).
              </div>
            )}

            <div className="flex flex-col gap-3">
              {data.predictions.map((p) => (
                <div
                  key={p.prediction_id}
                  className="bg-slate-900 rounded-2xl border border-slate-800 p-5"
                >
                  <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
                    <div className="flex items-center gap-3">
                      <span
                        className={`text-sm font-semibold px-2.5 py-0.5 rounded-full border ${
                          p.direction === "up"
                            ? "bg-green-500/10 text-green-400 border-green-500/30"
                            : "bg-red-500/10 text-red-400 border-red-500/30"
                        }`}
                      >
                        {p.direction === "up" ? "↑ Рост" : "↓ Падение"} · {p.confidence}%
                      </span>
                      <StatusBadge status={p.status} />
                      {p.synthetic && (
                        <span className="text-[10px] text-amber-400 border border-amber-500/30 bg-amber-500/10 rounded-full px-2 py-0.5">
                          демо-сид
                        </span>
                      )}
                      {p.risk_level && (
                        <span className="text-xs text-slate-500">риск: {p.risk_level}</span>
                      )}
                    </div>
                    <span className="text-xs text-slate-500 font-mono">
                      score {formatScore(p.score)}
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-3 text-xs text-slate-400 mb-3">
                    <div>
                      <span className="text-slate-600">Создан: </span>
                      {formatDateTime(p.created_at)}
                    </div>
                    <div>
                      <span className="text-slate-600">Срок: </span>
                      {formatDateTime(p.target_datetime)}
                    </div>
                    <div>
                      <span className="text-slate-600">Факт: </span>
                      {p.actual_price_change != null ? (
                        <span
                          className={`font-mono ${p.actual_price_change >= 0 ? "text-green-400" : "text-red-400"}`}
                        >
                          {formatPct(p.actual_price_change, true)}
                        </span>
                      ) : (
                        "—"
                      )}
                    </div>
                  </div>

                  {p.error_note && (
                    <div className="bg-red-500/5 border border-red-500/20 rounded-lg px-4 py-3 text-xs text-red-200/80 leading-relaxed">
                      {p.error_note}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </>
        )}
      </main>
    </div>
  );
}

function ScoreTooltip({ active, payload }: { active?: boolean; payload?: Array<{ payload: Record<string, unknown> }> }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs">
      <div className="text-slate-400">
        {new Date(p.ts as number).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" })}
      </div>
      <div className="font-mono mt-1">score {formatScore(p.score as number)}</div>
      <div className="text-slate-400">{STATUS_LABEL[String(p.status)] ?? String(p.status)}</div>
    </div>
  );
}
