import type { Explanation } from "../api/client";
import InfoTip from "./InfoTip";

function Sign({ value }: { value: number }) {
  if (value > 0.0005) return <span className="text-green-400">+</span>;
  if (value < -0.0005) return <span className="text-red-400">−</span>;
  return <span className="text-slate-500">·</span>;
}

export default function SignalsPanel({ explanation }: { explanation: Explanation }) {
  const parts = explanation.confidence_parts;
  const partLabels: Record<string, string> = {
    data_quality: "Качество данных",
    market_liquidity: "Ликвидность рынка",
    signal_agreement: "Согласованность сигналов",
    data_freshness: "Свежесть данных",
  };

  return (
    <div className="flex flex-col gap-4">
      <div>
        <div className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-slate-200">
          Вклад сигналов в прогноз
          <InfoTip text="Показано, на сколько п.п. каждый сигнал сдвигает вероятность относительно рыночной цены (по одному, без остальных)." />
        </div>
        <div className="flex flex-col gap-2">
          {explanation.signals.map((s) => (
            <div key={s.key} className="rounded-xl border border-slate-800 bg-slate-900 px-3 py-2">
              <div className="flex items-center justify-between text-sm">
                <span className="text-slate-300">{s.label}</span>
                <span className="font-mono text-slate-400">
                  w = {s.weight}
                  <span className="ml-2 text-xs text-slate-600">сигнал {s.value.toFixed(2)}</span>
                </span>
              </div>
              <div className="mt-1.5 flex items-center gap-2">
                <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      s.contribution_pp >= 0 ? "bg-green-500/70" : "bg-red-500/70"
                    }`}
                    style={{ width: `${Math.min(100, Math.abs(s.contribution_pp) * 4)}%` }}
                  />
                </div>
                <Sign value={s.contribution_pp} />
                <span className="w-14 text-right font-mono text-sm font-semibold text-slate-200">
                  {s.contribution_pp.toFixed(2)} п.п.
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div>
        <div className="mb-2 text-sm font-semibold text-slate-200">Из чего собран прогноз</div>
        <div className="flex flex-col gap-1.5">
          {explanation.reasons.map((r, i) => (
            <div key={i} className="flex items-start gap-2 text-sm">
              <span className="mt-px font-mono font-bold">
                <Sign value={r.sign === "·" ? 0 : r.sign === "+" ? 1 : -1} />
              </span>
              <span className="text-slate-400">{r.text}</span>
            </div>
          ))}
        </div>
      </div>

      {explanation.risk_factors.length > 0 && (
        <div>
          <div className="mb-2 text-sm font-semibold text-amber-300">Факторы риска</div>
          <ul className="flex flex-col gap-1.5">
            {explanation.risk_factors.map((f, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-amber-200/80">
                <span className="mt-0.5 text-amber-500">⚠</span>
                {f}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div>
        <div className="mb-2 text-sm font-semibold text-slate-200">Компоненты уверенности</div>
        <div className="flex flex-col gap-2">
          {Object.entries(parts).map(([key, value]) => (
            <div key={key} className="flex items-center gap-2 text-xs">
              <span className="w-44 shrink-0 text-slate-400">{partLabels[key] ?? key}</span>
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full bg-indigo-400/80 transition-all duration-500"
                  style={{ width: `${value * 100}%` }}
                />
              </div>
              <span className="w-12 text-right font-mono text-slate-300">
                {(value * 100).toFixed(0)}%
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
