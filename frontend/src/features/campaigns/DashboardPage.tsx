import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, queryKeys } from "../../lib/api";
import { useSession } from "../../store/session";
import { Badge, ErrorBox, PageHeader, Spinner, Stat } from "../../components/ui";

const usd = (n: number | null | undefined) => (n == null ? "—" : `$${n.toLocaleString("es-MX", { maximumFractionDigits: 2 })}`);
const num = (n: number | null | undefined, d = 2) => (n == null ? "—" : n.toFixed(d));

export default function DashboardPage() {
  const me = useSession((s) => s.me);
  const q = useQuery({ queryKey: queryKeys.campaigns, queryFn: api.campaigns, enabled: !!me?.niche });
  const rows = q.data?.campaigns ?? [];

  const spend = rows.reduce((a, c) => a + (c.spend_total_usd ?? 0), 0);
  const leads = rows.reduce((a, c) => a + (c.leads ?? 0), 0);
  const withRoas = rows.filter((c) => c.roas != null);
  const avgRoas = withRoas.length ? withRoas.reduce((a, c) => a + (c.roas ?? 0), 0) / withRoas.length : null;

  return (
    <>
      <PageHeader
        title={`Hola, ${me?.name?.split(" ")[0] ?? ""}`}
        subtitle={me?.business_name ? `${me.business_name} · ${me.city ?? ""}` : "Completa tu perfil para empezar."}
        action={<Link to="/brief" className="btn-primary">+ Nueva campaña</Link>}
      />

      {!me?.niche && (
        <div className="card mb-6 flex flex-wrap items-center justify-between gap-3 border-brand/40">
          <p className="text-sm">Antes de crear campañas, configura tu negocio y tus cuentas publicitarias.</p>
          <Link to="/onboarding" className="btn-primary">Configurar perfil</Link>
        </div>
      )}

      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Campañas" value={q.data?.total ?? "—"} />
        <Stat label="Inversión total" value={usd(spend)} />
        <Stat label="Leads" value={leads} />
        <Stat label="ROAS promedio" value={avgRoas == null ? "—" : `${avgRoas.toFixed(2)}x`} />
      </div>

      <div className="card overflow-hidden p-0">
        <div className="border-b border-line px-5 py-4 text-sm font-semibold">Campañas</div>
        {q.isLoading && <div className="p-5 text-sm text-muted"><Spinner label="Cargando…" /></div>}
        {q.isError && <div className="p-5"><ErrorBox error={q.error} /></div>}
        {q.isSuccess && rows.length === 0 && (
          <div className="p-10 text-center text-sm text-muted">
            Aún no hay campañas. <Link to="/brief" className="text-brand hover:underline">Crea la primera</Link>.
          </div>
        )}
        {rows.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase tracking-wide text-muted">
                <tr className="border-b border-line">
                  {["Campaña", "Plataforma", "Estado", "Salud", "Presupuesto/día", "Gasto", "CTR", "ROAS", "Leads"].map((h) => (
                    <th key={h} className="px-5 py-3 font-medium">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((c) => (
                  <tr key={c.id} className="border-b border-line/60 last:border-0 hover:bg-white/[0.02]">
                    <td className="px-5 py-3 font-medium">{c.name}</td>
                    <td className="px-5 py-3 text-muted">{c.platform === "META" ? "Meta" : "Google"}</td>
                    <td className="px-5 py-3">{c.status === "PAUSED" ? "Pausada" : c.status === "ACTIVE" ? "Activa" : "Finalizada"}</td>
                    <td className="px-5 py-3"><Badge value={c.health} /></td>
                    <td className="px-5 py-3">{usd(c.budget_daily_usd)}</td>
                    <td className="px-5 py-3">{usd(c.spend_total_usd)}</td>
                    <td className="px-5 py-3">{c.ctr == null ? "—" : `${num(c.ctr)}%`}</td>
                    <td className="px-5 py-3">{c.roas == null ? "—" : `${num(c.roas)}x`}</td>
                    <td className="px-5 py-3">{c.leads ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
