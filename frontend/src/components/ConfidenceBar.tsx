export default function ConfidenceBar({
  confidence,
  direction,
}: {
  confidence: number;
  direction: "up" | "down";
}) {
  const pct = Math.min(100, Math.max(0, confidence));
  const color = direction === "up" ? "bg-green-400" : "bg-red-400";
  return (
    <div className="flex items-center gap-3">
      <div className="flex-1 h-2.5 bg-slate-800 rounded-full overflow-hidden">
        <div
          className={`h-full ${color} rounded-full transition-all duration-700`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-lg font-bold font-mono w-16 text-right">{pct.toFixed(0)}%</span>
    </div>
  );
}
