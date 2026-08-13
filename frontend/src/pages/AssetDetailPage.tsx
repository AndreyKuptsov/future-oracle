import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getPrediction, PredictionDetail } from "../api/client";
import { DirectionBadge, RiskBadge } from "../components/Badges";
import ConfidenceBar from "../components/ConfidenceBar";
import { formatDateTime, formatPrice, formatScore } from "../lib/format";

export default function AssetDetailPage() {
  const { asset } = useParams<{ asset: string }>();
  const [data, setData] = useState<PredictionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!asset) return;
    setLoading(true);
    setError(null);
    getPrediction(asset)
      .then(setData)
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [asset]);

  if (loading) return <Shell asset={asset}>Загрузка…</Shell>;

  if (error || !data) {
    return (
      <Shell asset={asset}>
        <div className="bg-red-500/10 border border-red-500/30 text-red-300 rounded-lg p-4 text-sm">
          {error || "Нет данных."} Сначала запусти pipeline (POST /internal/run-pipeline).
        </div>
      </Shell>
    );
  }

  const maxAbs = Math.max(...data.arguments.map((m) => Math.abs(m.contribution)), 1e-6);

  return (
    <Shell asset={asset}>
      <div className="bg-slate-900 rounded-2xl border border-slate-800 p-6 flex flex-col gap-5">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-full bg-gradient-to-br from-slate-700 to-slate-800 border border-slate-700 flex items-center justify-center font-bold">
              {data.asset.slice(0, 1)}
            </div>
            <div>
              <div className="text-xl font-bold">{data.asset}</div>
              <div className="text-sm text-slate-500">{formatPrice(data.reference_price_usd)}</div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <DirectionBadge direction={data.direction} />
            <RiskBadge level={data.risk_level} />
          </div>
        </div>

        <div className="bg-slate-800/40 border border-slate-800 rounded-xl px-5 py-4">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-xs text-slate-500 uppercase tracking-wide">
              Уверенность в направлении {data.direction === "up" ? "роста" : "падения"}
            </span>
            <span className="text-xs text-slate-500">score {formatScore(data.score)}</span>
          </div>
          <ConfidenceBar confidence={data.confidence} direction={data.direction} />
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-sm">
          <Stat label="Прогноз до" value={formatDateTime(data.target_datetime)} />
          <Stat label="Создан" value={formatDateTime(data.created_at)} />
          <Stat label="P(рост)" value={`${(data.probability_up * 100).toFixed(1)}%`} mono />
        </div>

        <div className="bg-slate-800/50 border border-slate-700 rounded-lg px-4 py-3 text-sm text-slate-300">
          <span className="text-slate-500">Почему риск такой: </span>
          {data.risk_reason}
        </div>
      </div>

      <h2 className="text-lg font-semibold mt-8 mb-3">Из чего сложился прогноз</h2>
      <div className="bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-slate-500 text-xs border-b border-slate-800">
              <th className="px-4 py-3">Показатель</th>
              <th className="px-4 py-3 text-right">Значение</th>
              <th className="px-4 py-3 text-right">Вес</th>
              <th className="px-4 py-3">Вклад в score</th>
              <th className="px-4 py-3">Комментарий</th>
            </tr>
          </thead>
          <tbody>
            {data.arguments.map((m) => (
              <tr key={m.metric} className="border-b border-slate-800/60 last:border-0">
                <td className="px-4 py-3">{m.label}</td>
                <td className={`px-4 py-3 text-right font-mono ${m.value >= 0 ? "text-green-400" : "text-red-400"}`}>
                  {formatScore(m.value)}
                </td>
                <td className="px-4 py-3 text-right text-slate-400">{m.weight.toFixed(2)}</td>
                <td className="px-4 py-3">
                  <div className="flex flex-col gap-1 items-end">
                    <span className={`font-mono ${m.contribution >= 0 ? "text-green-400" : "text-red-400"}`}>
                      {formatScore(m.contribution)}
                    </span>
                    <div className="w-24 h-1.5 bg-slate-800 rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full ${m.contribution >= 0 ? "bg-green-500" : "bg-red-500"}`}
                        style={{ width: `${(Math.abs(m.contribution) / maxAbs) * 100}%` }}
                      />
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3 text-slate-400 text-xs">{m.comment || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h2 className="text-lg font-semibold mt-8 mb-3">Новости, влиявшие на оценку</h2>
      {data.news.length === 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 text-sm text-slate-500">
          За последние 24 часа по этому активу нет новостей (или заголовки не упоминают актив) —
          сигнал принят нейтральным.
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {data.news.map((n, i) => (
            <a
              key={i}
              href={n.link || undefined}
              target="_blank"
              rel="noreferrer"
              className="bg-slate-900 border border-slate-800 hover:border-slate-600 rounded-xl p-4 flex items-start gap-4 transition-colors"
            >
              <div
                className={`shrink-0 w-14 text-center rounded-lg py-1.5 text-xs font-bold border ${
                  n.score > 0
                    ? "bg-green-500/10 text-green-400 border-green-500/30"
                    : n.score < 0
                      ? "bg-red-500/10 text-red-400 border-red-500/30"
                      : "bg-slate-700/30 text-slate-300 border-slate-600/40"
                }`}
              >
                {formatScore(n.score)}
              </div>
              <div className="flex flex-col gap-1 min-w-0">
                <div className="text-sm font-medium leading-snug">{n.title}</div>
                <div className="text-xs text-slate-500">
                  {n.comment}
                  {n.used_llm ? (
                    <span className="ml-2 text-violet-400 border border-violet-500/30 bg-violet-500/10 rounded px-1.5 py-0.5">
                      оценено AI
                    </span>
                  ) : (
                    <span className="ml-2 text-slate-400 border border-slate-600/40 rounded px-1.5 py-0.5">
                      без AI
                    </span>
                  )}
                </div>
              </div>
            </a>
          ))}
        </div>
      )}

      <div className="mt-8 text-center">
        <Link
          to={`/asset/${data.asset}/history`}
          className="inline-block bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-lg px-6 py-2.5 text-sm font-medium transition-colors"
        >
          Посмотреть историю и точность →
        </Link>
      </div>
    </Shell>
  );
}

function Shell({ asset, children }: { asset: string | undefined; children: React.ReactNode }) {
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
          </div>
          <span className="text-[11px] text-slate-500 border border-slate-700 rounded-full px-2.5 py-1">
            Не является финансовой рекомендацией
          </span>
        </div>
      </header>
      <main className="max-w-4xl mx-auto px-6 py-8">{children}</main>
    </div>
  );
}

function Stat({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="bg-slate-800/50 border border-slate-800 rounded-xl px-4 py-3">
      <div className="text-[11px] text-slate-500 uppercase tracking-wide">{label}</div>
      <div className={`mt-1 text-base font-semibold ${mono ? "font-mono" : ""}`}>{value}</div>
    </div>
  );
}
