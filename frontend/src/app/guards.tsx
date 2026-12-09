import { useEffect, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, queryKeys } from "../lib/api";
import { useSession } from "../store/session";
import { ErrorBox, Spinner } from "../components/ui";

/** Requiere sesión; carga /auth/me y, si se pide, exige onboarding completo. */
export function RequireAuth({ children, onboarded = false }: { children: ReactNode; onboarded?: boolean }) {
  const token = useSession((s) => s.token);
  const setMe = useSession((s) => s.setMe);
  const loc = useLocation();

  const me = useQuery({ queryKey: queryKeys.me, queryFn: api.me, enabled: !!token, staleTime: 60_000 });

  useEffect(() => {
    if (me.data) setMe(me.data);
  }, [me.data, setMe]);

  if (!token) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  if (me.isLoading)
    return (
      <div className="grid h-full place-items-center text-sm text-muted">
        <Spinner label="Cargando tu cuenta…" />
      </div>
    );
  if (me.isError)
    return (
      <div className="mx-auto mt-20 max-w-md space-y-4">
        <ErrorBox error={me.error} />
        <a className="btn-ghost" href="/login">Volver a iniciar sesión</a>
      </div>
    );
  if (onboarded && me.data && !me.data.niche) return <Navigate to="/onboarding" replace />;
  return <>{children}</>;
}
