import { RISK_LABEL, STATUS_LABEL } from "../lib/format";

const RISK_CLASSES: Record<string, string> = {
  low: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
  medium: "bg-amber-500/10 text-amber-400 border-amber-500/30",
  high: "bg-red-500/10 text-red-400 border-red-500/30",
};

export function RiskBadge({ level }: { level: string | null | undefined }) {
  if (!level) return null;
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full border text-xs font-medium ${RISK_CLASSES[level] ?? "bg-slate-500/10 text-slate-300 border-slate-500/30"}`}
    >
      Риск: {RISK_LABEL[level] ?? level}
    </span>
  );
}

const DIRECTION_CLASSES: Record<string, string> = {
  up: "bg-green-500/10 text-green-400 border-green-500/30",
  down: "bg-red-500/10 text-red-400 border-red-500/30",
};

export function DirectionBadge({ direction }: { direction: string | null | undefined }) {
  if (!direction) return null;
  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border text-sm font-semibold ${DIRECTION_CLASSES[direction] ?? "bg-slate-500/10 text-slate-300 border-slate-500/30"}`}
    >
      {direction === "up" ? "↑" : "↓"} {direction === "up" ? "Рост" : "Падение"}
    </span>
  );
}

const STATUS_CLASSES: Record<string, string> = {
  pending: "bg-slate-500/10 text-slate-300 border-slate-500/30",
  correct: "bg-green-500/10 text-green-400 border-green-500/30",
  wrong: "bg-red-500/10 text-red-400 border-red-500/30",
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full border text-xs font-medium ${STATUS_CLASSES[status] ?? ""}`}
    >
      {STATUS_LABEL[status] ?? status}
    </span>
  );
}
