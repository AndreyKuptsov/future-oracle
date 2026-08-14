import { useEffect, useReducer } from "react";

export default function LiveIndicator({
  pollMs,
  lastUpdatedAt,
}: {
  pollMs: number;
  lastUpdatedAt: number | null;
}) {
  const [, forceTick] = useReducer((x: number) => x + 1, 0);

  useEffect(() => {
    const id = setInterval(forceTick, 500);
    return () => clearInterval(id);
  }, []);

  const secondsLeft =
    lastUpdatedAt == null
      ? null
      : Math.max(0, Math.ceil((pollMs - (Date.now() - lastUpdatedAt)) / 1000));

  return (
    <span
      className="inline-flex items-center gap-1.5 text-[11px] text-emerald-400"
      title="Данные обновляются автоматически"
    >
      <span className="relative flex h-2 w-2">
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
        <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-400" />
      </span>
      <span className="font-medium">live</span>
      {secondsLeft != null && (
        <span className="text-slate-500">· обновление через {secondsLeft}с</span>
      )}
    </span>
  );
}
