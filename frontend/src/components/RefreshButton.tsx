export default function RefreshButton({
  onClick,
  refreshing = false,
}: {
  onClick: () => void;
  refreshing?: boolean;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={refreshing}
      aria-label="Обновить данные"
      title="Обновить данные"
      className="inline-flex items-center gap-2 rounded-full border border-slate-700 bg-slate-800/60 px-3 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:border-slate-500 hover:text-slate-100 disabled:opacity-60"
    >
      <svg
        className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`}
        viewBox="0 0 20 20"
        fill="currentColor"
        aria-hidden
      >
        <path
          fillRule="evenodd"
          d="M4 2a1 1 0 011 1v2.101a7.002 7.002 0 11-3.9 6.5 1 1 0 112 0 5 5 0 109.4 2.5A5 5 0 017 8v3a1 1 0 11-2 0V3a1 1 0 011-1z"
          clipRule="evenodd"
        />
      </svg>
      {refreshing ? "Обновляю…" : "Обновить"}
    </button>
  );
}
