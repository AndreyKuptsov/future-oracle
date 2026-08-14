import { formatAge, minutesSince } from "../lib/format";
import LiveIndicator from "./LiveIndicator";
import RefreshButton from "./RefreshButton";

const STALE_AFTER_MINUTES = 70;

export default function FreshnessBadge({
  updatedAt,
  pollMs,
  lastUpdatedAt,
  onRefresh,
  refreshing = false,
  showAge = true,
}: {
  updatedAt: string | null | undefined;
  pollMs: number;
  lastUpdatedAt: number | null;
  onRefresh: () => void;
  refreshing?: boolean;
  showAge?: boolean;
}) {
  const age = minutesSince(updatedAt);
  const stale = age != null && age > STALE_AFTER_MINUTES;
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
      <LiveIndicator pollMs={pollMs} lastUpdatedAt={lastUpdatedAt} />
      {showAge && (
        <span
          className={`text-[11px] ${stale ? "text-amber-400" : "text-slate-500"}`}
          title={updatedAt ? `Последнее обновление: ${formatAge(updatedAt)}` : undefined}
        >
          {age == null ? "нет данных" : stale ? "данные устарели" : `обновлено ${formatAge(updatedAt)}`}
        </span>
      )}
      <RefreshButton onClick={onRefresh} refreshing={refreshing} />
    </div>
  );
}
