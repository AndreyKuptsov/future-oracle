import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  ReferenceLine,
} from "recharts";
import type { StatsBlock } from "../api/client";

export default function CalibrationChart({ stats }: { stats: StatsBlock }) {
  if (!stats.count) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6 text-center text-sm text-slate-500">
        Нет результатов для калибровки
      </div>
    );
  }

  const data = stats.calibration.map((b) => ({
    name: b.range,
    count: b.count,
    actual_frequency: b.actual_frequency,
    mean: b.mean_probability,
  }));

  return (
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
          <XAxis dataKey="name" tick={{ fill: "#64748b", fontSize: 11 }} />
          <YAxis domain={[0, 1]} tick={{ fill: "#64748b", fontSize: 11 }} />
          <Tooltip
            contentStyle={{
              backgroundColor: "#0f172a",
              border: "1px solid #334155",
              borderRadius: 8,
              fontSize: 12,
            }}
            labelStyle={{ color: "#e2e8f0" }}
            formatter={(value: number | string, name: string) => {
              if (name === "count") return [value, "прогнозов"];
              return [(Number(value) * 100).toFixed(0) + "%", "сбылось"];
            }}
          />
          <ReferenceLine y={0.5} stroke="#334155" strokeDasharray="4 4" />
          <Bar dataKey="actual_frequency" fill="#34d399" radius={[4, 4, 0, 0]} />
          <Bar dataKey="mean" fill="#818cf8" radius={[4, 4, 0, 0]} fillOpacity={0.55} />
        </BarChart>
      </ResponsiveContainer>
      <div className="mt-1 flex items-center gap-4 text-[11px] text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-sm bg-emerald-400" /> фактическая частота
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-sm bg-indigo-400" /> средняя вероятность прогноза
        </span>
        <span className="ml-auto">идеально калиброванный прогноз: точки совпадают</span>
      </div>
    </div>
  );
}
