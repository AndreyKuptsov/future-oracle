export default function ErrorBox({
  message,
  onRetry,
  hint,
}: {
  message: string;
  onRetry: () => void;
  hint?: string;
}) {
  return (
    <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-5 text-sm text-red-200">
      <div className="flex items-center gap-2 font-semibold text-red-300">
        <svg className="h-5 w-5 shrink-0" viewBox="0 0 20 20" fill="currentColor" aria-hidden>
          <path
            fillRule="evenodd"
            d="M18 10A8 8 0 11 2 10a8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z"
            clipRule="evenodd"
          />
        </svg>
        Не удалось получить данные
      </div>
      <p className="mt-1.5 text-red-200/80">{message}</p>
      {hint && <p className="mt-2 text-xs text-red-200/60">{hint}</p>}
      <button
        type="button"
        onClick={onRetry}
        className="mt-4 inline-flex items-center gap-2 rounded-lg border border-red-400/40 bg-red-500/20 px-4 py-2 text-sm font-medium text-red-100 transition-colors hover:bg-red-500/30"
      >
        <svg className="h-4 w-4" viewBox="0 0 20 20" fill="currentColor" aria-hidden>
          <path
            fillRule="evenodd"
            d="M4 2a1 1 0 011 1v2.101a7.002 7.002 0 11-3.9 6.5 1 1 0 112 0 5 5 0 109.4 2.5A5 5 0 017 8v3a1 1 0 11-2 0V3a1 1 0 011-1z"
            clipRule="evenodd"
          />
        </svg>
        Повторить
      </button>
    </div>
  );
}
