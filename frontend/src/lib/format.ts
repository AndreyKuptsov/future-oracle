export function formatPrice(value: number | null | undefined): string {
  if (value == null) return "—";
  if (value >= 1000) return "$" + value.toLocaleString("en-US", { maximumFractionDigits: 0 });
  return "$" + value.toFixed(2);
}

export function formatPct(value: number | null | undefined, signed = false): string {
  if (value == null) return "—";
  const s = signed && value > 0 ? "+" : "";
  return s + value.toFixed(1) + "%";
}

export function formatScore(value: number | null | undefined): string {
  if (value == null) return "—";
  const s = value > 0 ? "+" : "";
  return s + value.toFixed(3);
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" });
}

export const DIRECTION_LABEL: Record<string, string> = { up: "Рост", down: "Падение" };
export const RISK_LABEL: Record<string, string> = { low: "Низкий", medium: "Средний", high: "Высокий" };
export const STATUS_LABEL: Record<string, string> = {
  pending: "Ожидает проверки",
  correct: "Сбылся",
  wrong: "Не сбылся",
};
