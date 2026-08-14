export function formatProb(value: number | null | undefined, digits = 1): string {
  if (value == null) return "—";
  return (value * 100).toFixed(digits) + "%";
}

export function formatUsd(value: number | null | undefined): string {
  if (value == null) return "—";
  if (value >= 1_000_000) return "$" + (value / 1_000_000).toFixed(1) + "M";
  if (value >= 1_000) return "$" + (value / 1_000).toFixed(0) + "K";
  return "$" + value.toFixed(0);
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" });
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString("ru-RU", { dateStyle: "medium" });
}

export function minutesSince(iso: string | null | undefined): number | null {
  if (!iso) return null;
  const diff = Date.now() - new Date(iso).getTime();
  return Math.max(0, Math.floor(diff / 60000));
}

export function formatAge(iso: string | null | undefined): string {
  const m = minutesSince(iso);
  if (m == null) return "—";
  if (m < 1) return "только что";
  if (m < 60) return `${m} мин назад`;
  const h = Math.floor(m / 60);
  const rest = m % 60;
  return rest ? `${h} ч ${rest} мин назад` : `${h} ч назад`;
}

export const RISK_LABEL: Record<string, string> = { low: "Низкий", medium: "Средний", high: "Высокий" };
export const CATEGORY_LABEL: Record<string, string> = {
  Politics: "Политика",
  Crypto: "Крипто",
  Sports: "Спорт",
  Culture: "Культура",
  Other: "Другое",
};
