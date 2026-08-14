import { NavLink } from "react-router-dom";
import FreshnessBadge from "./FreshnessBadge";

const NAV_ITEMS = [
  { to: "/", label: "Дашборд" },
  { to: "/markets", label: "Рынки" },
  { to: "/performance", label: "Эффективность" },
];

export default function Shell({
  subtitle,
  updatedAt,
  pollMs,
  lastUpdatedAt,
  onRefresh,
  refreshing = false,
  children,
}: {
  subtitle: string;
  updatedAt: string | null | undefined;
  pollMs: number;
  lastUpdatedAt: number | null;
  onRefresh: () => void;
  refreshing?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="sticky top-0 z-10 border-b border-slate-800 bg-slate-900/60 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-6">
          <div className="flex items-center gap-4">
            <NavLink to="/" className="flex items-center gap-2">
              <img src="/icon.png" alt="Future Oracle" className="h-8 w-8 rounded-lg" />
              <div>
                <div className="text-lg font-bold leading-tight tracking-tight">
                  Future <span className="text-indigo-400">Oracle</span>
                </div>
                <div className="text-[11px] text-slate-400">{subtitle}</div>
              </div>
            </NavLink>
            <nav className="ml-2 hidden items-center gap-1 sm:flex">
              {NAV_ITEMS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                      isActive ? "bg-slate-800 text-white" : "text-slate-400 hover:text-slate-200"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>
          </div>
          <div className="flex items-center gap-3">
            <FreshnessBadge
              updatedAt={updatedAt}
              pollMs={pollMs}
              lastUpdatedAt={lastUpdatedAt}
              onRefresh={onRefresh}
              refreshing={refreshing}
            />
            <span className="hidden rounded-full border border-slate-700 px-2.5 py-1 text-[10px] text-slate-500 lg:inline-block">
              Объяснимый прогноз для рынков предсказаний
            </span>
          </div>
        </div>
      </header>

      <nav className="mx-auto flex max-w-6xl gap-1 px-4 pt-3 sm:hidden sm:px-6">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === "/"}
            className={({ isActive }) =>
              `rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                isActive ? "bg-slate-800 text-white" : "text-slate-400 hover:text-slate-200"
              }`
            }
          >
            {item.label}
          </NavLink>
        ))}
      </nav>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">{children}</main>

      <footer className="border-t border-slate-800 py-4 text-center text-[11px] text-slate-500">
        Учебный прототип. Не является финансовой рекомендацией: реальные деньги и торговые операции
        не используются, проект не обещает доходность.
      </footer>
    </div>
  );
}
