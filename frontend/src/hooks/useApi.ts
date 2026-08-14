import { useCallback, useEffect, useRef, useState } from "react";

type Options<T> = {
  pollMs?: number;
  resetKey?: unknown;
  onSuccess?: (data: T) => void;
};

/**
 * Загрузка данных с опциональным поллингом.
 *
 * - `loading` — только первичная загрузка (при refresh старые данные не мигают);
 * - `refreshing` — идёт фоновое обновление, когда данные уже есть (для спиннера кнопки);
 * - если refresh упал, но данные были — данные остаются, ошибка приходит в `error`;
 * - `resetKey` перезапускает загрузку при смене (например, между активами).
 */
export function useApi<T>(fetcher: () => Promise<T>, options: Options<T> = {}) {
  const { pollMs = 0, resetKey, onSuccess } = options;
  const [data, setData] = useState<T | null>(null);
  const [hasData, setHasData] = useState(false);
  const [loading, setLoading] = useState(true);
  const [inflight, setInflight] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdatedAt, setLastUpdatedAt] = useState<number | null>(null);
  const [version, setVersion] = useState(0);

  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const onSuccessRef = useRef(onSuccess);
  onSuccessRef.current = onSuccess;
  const hasDataRef = useRef(false);

  const refresh = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    let cancelled = false;
    const run = () => {
      if (!hasDataRef.current) setLoading(true);
      setInflight(true);
      fetcherRef.current()
        .then((d) => {
          if (cancelled) return;
          hasDataRef.current = true;
          setHasData(true);
          setData(d);
          setError(null);
          setLastUpdatedAt(Date.now());
          onSuccessRef.current?.(d);
        })
        .catch((e) => {
          if (cancelled) return;
          setError(e instanceof Error ? e.message : String(e));
        })
        .finally(() => {
          if (cancelled) return;
          setInflight(false);
          setLoading(false);
        });
    };
    run();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version, resetKey]);

  useEffect(() => {
    if (!pollMs) return;
    const id = setInterval(refresh, pollMs);
    return () => clearInterval(id);
  }, [pollMs, refresh]);

  return { data, loading, refreshing: inflight && hasData, error, refresh, lastUpdatedAt };
}
