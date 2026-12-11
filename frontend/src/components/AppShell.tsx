import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { useSession } from "../store/session";

const NAV = [
  { to: "/dashboard", label: "Dashboard" },
  { to: "/brief", label: "1 · Estrategia IA" },
  { to: "/creatives", label: "2 · Creativos IA" },
  { to: "/launch", label: "3 · Lanzar Meta" },
  { to: "/content", label: "4 · Publicaciones IA" },
  { to: "/onboarding", label: "Perfil y cuentas" },
  { to: "/infra", label: "Infraestructura" },
];

export function Logo() {
  return (
    <div className="flex items-center gap-2">
      <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-brand to-brand-2" />
      <div className="leading-tight">
        <div className="text-sm font-bold">AdQuantum</div>
        <div className="text-[10px] uppercase tracking-widest text-muted">by Virtuoso</div>
      </div>
    </div>
  );
}

export function AppShell() {
  const { me, logout } = useSession();
  const qc = useQueryClient();
  const nav = useNavigate();

  const onLogout = () => {
    logout();
    qc.clear();
    nav("/login");
  };

  return (
    <div className="flex min-h-full">
      <aside className="hidden w-60 shrink-0 flex-col border-r border-line bg-panel p-4 md:flex">
        <Logo />
        <nav className="mt-8 flex flex-col gap-1">
          {NAV.map((n) => (
            <NavLink
              key={n.to}
              to={n.to}
              className={({ isActive }) =>
                `rounded-lg px-3 py-2 text-sm ${isActive ? "bg-brand/15 font-semibold text-white" : "text-slate-400 hover:bg-white/5 hover:text-slate-100"}`
              }
            >
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto flex items-center gap-3 border-t border-line pt-4">
          {me?.picture ? (
            <img src={me.picture} alt="" className="h-8 w-8 rounded-full" referrerPolicy="no-referrer" />
          ) : (
            <div className="h-8 w-8 rounded-full bg-line" />
          )}
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm font-medium">{me?.business_name || me?.name || "—"}</div>
            <div className="truncate text-xs text-muted">{me?.email}</div>
          </div>
          <button onClick={onLogout} className="text-xs text-muted hover:text-white" title="Cerrar sesión">
            Salir
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-line p-4 md:hidden">
          <Logo />
          <button onClick={onLogout} className="text-xs text-muted">Salir</button>
        </header>
        <nav className="flex gap-1 overflow-x-auto border-b border-line px-2 py-2 md:hidden">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} className={({ isActive }) => `whitespace-nowrap rounded-md px-3 py-1.5 text-xs ${isActive ? "bg-brand/20 text-white" : "text-slate-400"}`}>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <main className="mx-auto w-full max-w-6xl flex-1 p-5 md:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
