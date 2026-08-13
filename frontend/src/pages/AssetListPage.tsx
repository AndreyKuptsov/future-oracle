import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getAssets, AssetSummary } from "../api/client";
import { RiskBadge } from "../components/Badges";
import { formatPrice, formatScore } from "../lib/format";

export default function AssetListPage() {
  const [assets, setAssets] = useState<AssetSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getAssets()
      .then(setAssets)
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/60 backdrop-blur sticky top-0 z-10">
        <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold tracking-tight">🔮 Future Oracle</h1>
            <p className="text-slate-400 text-xs mt-0.5">
              Прогноз направления цены BTC / ETH / SOL на 24 часа
            </p>
          </div>
          <span className="text-[11px] text-slate-500 border border-slate-700 rounded-full px-2.5 py-1">
            Не является финансовой рекомендацией
          </span>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-6 py-8">
        {loading && <p className="text-slate-400">Загрузка данных…</p>}
        {error && (
          <div className="bg-red-500/10 border border-red-500/30 text-red-300 rounded-lg p-4 text-sm">
            Не удалось получить данные: {error}. Проверь, что backend запущен (uvicorn на :8000).
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {assets.map((a) => (
            <div
              key={a.asset}
              className="bg-slate-900 rounded-2xl border border-slate-800 hover:border-slate-600 transition-colors p-5 flex flex-col gap-3"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-gradient-to-br from-slate-700 to-slate-800 border border-slate-700 flex items-center justify-center font-bold text-sm">
                    {a.asset.slice(0, 1)}
                  </div>
                  <div>
                    <div className="font-bold">{a.asset}</div>
                    <div className="text-xs text-slate-500">{formatPrice(a.reference_price_usd)}</div>
                  </div>
                </div>
                <RiskBadge level={a.risk_level} />
              </div>

              {a.direction ? (
                <div
                  className={`text-2xl font-bold ${a.direction === "up" ? "text-green-400" : "text-red-400"}`}
                >
                  {a.direction === "up" ? "↑" : "↓"}{" "}
                  {a.direction === "up" ? "Рост" : "Падение"}
                  <span className="text-slate-400 text-lg font-semibold ml-1.5">{a.confidence}%</span>
                </div>
              ) : (
                <div className="text-slate-500 text-sm">Нет данных — запусти pipeline</div>
              )}

              <div className="text-xs text-slate-500">
                Score: <span className="text-slate-300 font-mono">{formatScore(a.score)}</span>
                {a.updated_at && (
                  <span className="ml-2">
                    · {new Date(a.updated_at).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })}
                  </span>
                )}
              </div>

              <div className="flex gap-2 mt-auto pt-1">
                <Link
                  to={`/asset/${a.asset}`}
                  className="flex-1 text-center bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-lg py-2 text-sm font-medium transition-colors"
                >
                  Карточка прогноза
                </Link>
                <Link
                  to={`/asset/${a.asset}/history`}
                  className="flex-1 text-center bg-slate-800 hover:bg-slate-700 border border-slate-700 rounded-lg py-2 text-sm font-medium transition-colors"
                >
                  История
                </Link>
              </div>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
