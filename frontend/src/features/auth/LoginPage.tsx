import { Navigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, queryKeys } from "../../lib/api";
import { useSession } from "../../store/session";
import { Logo } from "../../components/AppShell";

export default function LoginPage() {
  const token = useSession((s) => s.token);
  const health = useQuery({ queryKey: queryKeys.health, queryFn: api.health, retry: 1 });

  if (token) return <Navigate to="/dashboard" replace />;

  return (
    <div className="relative grid min-h-full place-items-center overflow-hidden p-6">
      <div className="pointer-events-none absolute -top-40 left-1/2 h-[480px] w-[480px] -translate-x-1/2 rounded-full bg-brand/25 blur-[120px]" />
      <div className="card relative w-full max-w-sm p-8 text-center">
        <div className="flex justify-center"><Logo size="lg" /></div>
        <h1 className="mt-7 text-xl font-bold">Campañas con IA para tu negocio</h1>
        <p className="mt-2 text-sm text-muted">
          Estrategia automática, espionaje de Meta Ads Library, creativos y publicaciones con IA desde un solo lugar.
        </p>
        <a href={api.googleLoginUrl()} className="btn-primary mt-8 w-full">
          <svg width="16" height="16" viewBox="0 0 48 48" aria-hidden><path fill="currentColor" d="M44.5 20H24v8.5h11.8C34.7 33.9 30.1 37 24 37c-7.2 0-13-5.8-13-13s5.8-13 13-13c3.1 0 5.9 1.1 8.1 2.9l6.4-6.4C34.6 4.1 29.6 2 24 2 11.8 2 2 11.8 2 24s9.8 22 22 22c11 0 21-8 21-22 0-1.3-.2-2.7-.5-4z"/></svg>
          Entrar con Google
        </a>
        <div className="mt-6 flex items-center justify-center gap-2 text-xs text-muted">
          <span className={`h-2 w-2 rounded-full ${health.isSuccess ? "bg-emerald-400" : health.isError ? "bg-red-400" : "bg-slate-500"}`} />
          {health.isSuccess ? `API en línea · v${health.data.version}` : health.isError ? "API no disponible" : "Verificando API…"}
        </div>
      </div>
    </div>
  );
}
