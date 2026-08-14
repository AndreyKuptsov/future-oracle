import { formatProb } from "../lib/format";

function pos(p: number): number {
  return Math.max(0, Math.min(100, p * 100));
}

export default function ProbabilityBar({
  market,
  predicted,
  firstLabel,
  secondLabel,
}: {
  market: number;
  predicted: number;
  firstLabel: string;
  secondLabel: string;
}) {
  return (
    <div className="select-none">
      <div className="relative h-3 rounded-full bg-slate-800">
        <div
          className="absolute inset-y-0 left-0 rounded-l-full bg-indigo-500/70 transition-all duration-700"
          style={{ width: `${pos(market)}%` }}
        />
        <div className="absolute inset-y-0 w-px bg-slate-950/60" style={{ left: "50%" }} />
        <div
          className="absolute top-1/2 h-4.5 w-4.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-emerald-400 shadow-lg transition-all duration-700"
          style={{ left: `${pos(predicted)}%` }}
        />
      </div>
      <div className="mt-2 grid grid-cols-3 gap-2 text-xs">
        <div className="text-slate-400">
          <div className="text-[10px] uppercase tracking-wide text-slate-500">Рынок</div>
          <div className="font-mono font-bold text-slate-200">{formatProb(market)}</div>
        </div>
        <div className="text-center text-slate-400">
          <div className="text-[10px] uppercase tracking-wide text-slate-500">Прогноз</div>
          <div className="font-mono font-bold text-emerald-400">{formatProb(predicted)}</div>
        </div>
        <div className="text-right text-slate-500">
          <div className="text-[10px] uppercase tracking-wide text-slate-600">
            {firstLabel} · {secondLabel}
          </div>
          <div className="font-mono text-slate-400">
            {(predicted - market) >= 0 ? "+" : ""}
            {((predicted - market) * 100).toFixed(1)} п.п.
          </div>
        </div>
      </div>
    </div>
  );
}
