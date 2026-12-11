import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, queryKeys } from "../../lib/api";
import { useSession } from "../../store/session";
import { Badge, ErrorBox, PageHeader, Spinner, Stat } from "../../components/ui";

const usd = (n: number | null | undefined) => (n == null ? "—" : `$${n.toLocaleString("es-MX", { maximumFractionDigits: 2 })}`);
const num = (n: number | null | undefined, d = 2) => (n == null ? "—" : n.toFixed(d));

const QUICK_GOALS = [
  { goal: "WHATSAPP", icon: "💬", title: "Mensajes WhatsApp", sub: "Citas y ventas directas por chat" },
  { goal: "LEADS", icon: "🎯", title: "Clientes potenciales", sub: "Prospectos calificados en tu zona" },
  { goal: "AWARENESS", icon: "📣", title: "Reconocimiento", sub: "Haz visible tu marca en tu ciudad" },
  { goal: "REACH", icon: "📡", title: "Alcance máximo", sub: "Llega a miles de personas cerca de ti" },
];

export default function DashboardPage() {
  const me = useSession((s) => s.me);
  const qc = useQueryClient();
  const [notice, setNotice] = useState<string | null>(null);
  const [actionErr, setActionErr] = useState<unknown>(null);

  const q = useQuery({ queryKey: queryKeys.campaigns, queryFn: api.campaigns });
  const rows = q.data?.campaigns ?? [];

  const syncMut = useMutation({
    mutationFn: (id: string) => api.syncCampaign(id),
    onSuccess: async () => {
      setActionErr(null);
      setNotice("Métricas sincronizadas desde Meta Ads.");
      await qc.invalidateQueries({ queryKey: queryKeys.campaigns });
    },
    onError: (e) => setActionErr(e),
  });

  const statusMut = useMutation({
    mutationFn: ({ id, next }: { id: string; next: "ACTIVE" | "PAUSED" }) => api.toggleCampaignStatus(id, next, true),
    onSuccess: async (r) => {
      setActionErr(null);
      setNotice(`Campaña actualizada a ${r.status}.`);
      await qc.invalidateQueries({ queryKey: queryKeys.campaigns });
    },
    onError: (e) => setActionErr(e),
  });

  const swapMut = useMutation({
    mutationFn: (id: string) => api.proposeSwap(id),
    onSuccess: async () => {
      setActionErr(null);
      setNotice("Propuesta de Creative Swap generada por el motor RL.");
      await qc.invalidateQueries({ queryKey: queryKeys.campaigns });
    },
    onError: (e) => setActionErr(e),
  });

  const spend = rows.reduce((a, c) => a + (c.spend_total_usd ?? 0), 0);
  const leads = rows.reduce((a, c) => a + (c.leads ?? 0), 0);
  const cpl = leads > 0 ? spend / leads : null;

  return (
    <>
      <PageHeader
        title={`Hola, ${me?.name?.split(" ")[0] ?? ""}`}
        subtitle={me?.business_name ? `${me.business_name} · ${me.city ?? "Meta Ads"}` : "Crea tu campaña en 5 clics con IA predictiva y mapa geográfico."}
        action={
          <div className="flex flex-wrap gap-2">
            <Link to="/content" className="btn-ghost">
              📲 Publicaciones IA
            </Link>
            <Link to="/brief" className="btn-primary">
              ✨ Crear campaña
            </Link>
          </div>
        }
      />

      {/* Panel de inicio rápido: 1 clic por objetivo */}
      <div className="card mb-6 space-y-3 border-brand/30">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="text-sm font-semibold text-white">Crear campaña en 5 clics · Elige tu objetivo</div>
            <p className="text-xs text-muted">Ads Quantum selecciona automáticamente intereses, edades, sexo y mapa de tu zona.</p>
          </div>
          {!me?.niche && (
            <Link to="/onboarding" className="text-xs text-brand hover:underline">
              Conectar cuenta Meta Ads →
            </Link>
          )}
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {QUICK_GOALS.map((g) => (
            <Link
              key={g.goal}
              to={`/brief?goal=${g.goal}`}
              className="rounded-xl border border-line bg-ink/70 p-3.5 transition hover:border-brand hover:bg-brand/10"
            >
              <div className="text-xl">{g.icon}</div>
              <div className="mt-1.5 text-sm font-semibold text-white">{g.title}</div>
              <div className="mt-0.5 text-xs text-muted">{g.sub}</div>
            </Link>
          ))}
        </div>
      </div>

      {notice && (
        <div className="mb-4 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-300">
          {notice}
        </div>
      )}
      <div className="mb-4">
        <ErrorBox error={actionErr} />
      </div>

      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Campañas Meta" value={q.data?.total ?? "—"} />
        <Stat label="Inversión total" value={usd(spend)} />
        <Stat label="Leads / Mensajes" value={leads} />
        <Stat label="CPL promedio" value={cpl == null ? "—" : usd(cpl)} />
      </div>

      <div className="card overflow-hidden p-0">
        <div className="border-b border-line px-5 py-4 text-sm font-semibold">Tus campañas Meta Ads</div>
        {q.isLoading && (
          <div className="p-5 text-sm text-muted">
            <Spinner label="Cargando…" />
          </div>
        )}
        {q.isError && (
          <div className="p-5">
            <ErrorBox error={q.error} />
          </div>
        )}
        {q.isSuccess && rows.length === 0 && (
          <div className="p-10 text-center text-sm text-muted">
            Aún no hay campañas creadas.{" "}
            <Link to="/brief" className="text-brand hover:underline">
              Haz clic aquí para crear tu primera campaña en 5 pasos
            </Link>
            .
          </div>
        )}
        {rows.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase tracking-wide text-muted">
                <tr className="border-b border-line">
                  {["Campaña", "Estado", "Salud RL", "Presupuesto/día", "Gasto", "CTR", "Leads", "Acciones"].map((h) => (
                    <th key={h} className="px-4 py-3 font-medium">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((c) => (
                  <tr key={c.id} className="border-b border-line/60 last:border-0 hover:bg-white/[0.02]">
                    <td className="px-4 py-3 font-medium">{c.name}</td>
                    <td className="px-4 py-3">{c.status === "PAUSED" ? "Pausada" : c.status === "ACTIVE" ? "Activa" : "Finalizada"}</td>
                    <td className="px-4 py-3">
                      <Badge value={c.health} />
                    </td>
                    <td className="px-4 py-3">{usd(c.budget_daily_usd)}</td>
                    <td className="px-4 py-3">{usd(c.spend_total_usd)}</td>
                    <td className="px-4 py-3">{c.ctr == null ? "—" : `${num(c.ctr)}%`}</td>
                    <td className="px-4 py-3">{c.leads ?? "—"}</td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1.5">
                        {c.platform_campaign_id && (
                          <button
                            type="button"
                            className="rounded border border-line px-2 py-1 text-xs hover:bg-white/10"
                            disabled={syncMut.isPending}
                            onClick={() => syncMut.mutate(c.id)}
                          >
                            Sincronizar
                          </button>
                        )}
                        <button
                          type="button"
                          className="rounded border border-line px-2 py-1 text-xs hover:bg-white/10"
                          disabled={statusMut.isPending}
                          onClick={() => statusMut.mutate({ id: c.id, next: c.status === "ACTIVE" ? "PAUSED" : "ACTIVE" })}
                        >
                          {c.status === "ACTIVE" ? "Pausar" : "Activar"}
                        </button>
                        <button
                          type="button"
                          className="rounded border border-brand/40 bg-brand/10 px-2 py-1 text-xs text-brand hover:bg-brand/20"
                          disabled={swapMut.isPending}
                          onClick={() => swapMut.mutate(c.id)}
                        >
                          Swap IA
                        </button>
                      </div>
                    </td>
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
