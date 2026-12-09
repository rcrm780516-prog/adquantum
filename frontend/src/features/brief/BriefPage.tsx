import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useDraft } from "../../store/draft";
import { useSession } from "../../store/session";
import type { BriefRequest, Platform } from "../../types/api";
import { ErrorBox, Field, PageHeader, Spinner } from "../../components/ui";

export default function BriefPage() {
  const me = useSession((s) => s.me);
  const { strategy, matches, brief, setBriefResult, selectedCopy, selectCopy } = useDraft();
  const nav = useNavigate();
  const [form, setForm] = useState<BriefRequest>(
    brief ?? {
      product_name: "",
      description: "",
      target_audience: "",
      budget_daily_usd: 10,
      geo: me?.city ? `LOCAL: ${me.city}, México` : "NATIONAL",
      brand_colors: "",
      brand_style: "",
      platform: "META",
    },
  );
  const set = (k: keyof BriefRequest) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [k]: k === "budget_daily_usd" ? Number(e.target.value) : e.target.value }));

  const run = useMutation({
    mutationFn: () => api.processBrief({ ...form, brand_colors: form.brand_colors || undefined, brand_style: form.brand_style || undefined }),
    onSuccess: (r) => setBriefResult(form, r.strategy, r.vector_db_matches),
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    run.mutate();
  };

  const setup = strategy?.automated_campaign_setup;

  return (
    <>
      <PageHeader title="Brief de campaña" subtitle="Describe qué quieres vender. La IA arma estrategia, copys y prompts de imagen." />
      <div className="grid gap-6 lg:grid-cols-5">
        <form onSubmit={submit} className="card space-y-4 lg:col-span-2">
          <Field label="Producto o servicio">
            <input className="input" required value={form.product_name} onChange={set("product_name")} placeholder="Consulta de rinoplastia" />
          </Field>
          <Field label="Descripción">
            <textarea className="input min-h-24" required value={form.description} onChange={set("description")} placeholder="Qué incluye, diferenciales, precio…" />
          </Field>
          <Field label="Público objetivo">
            <input className="input" required value={form.target_audience} onChange={set("target_audience")} placeholder="Mujeres 25-45, interesadas en estética" />
          </Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Presupuesto diario (USD)">
              <input className="input" type="number" min={1} step="0.5" required value={form.budget_daily_usd} onChange={set("budget_daily_usd")} />
            </Field>
            <Field label="Plataforma">
              <select className="input" value={form.platform} onChange={(e) => setForm((f) => ({ ...f, platform: e.target.value as Platform }))}>
                <option value="META">Meta Ads</option>
                <option value="GOOGLE_ADS">Google Ads</option>
              </select>
            </Field>
          </div>
          <Field label="Ubicación" hint='"NATIONAL" o "LOCAL: Ciudad, País"'>
            <input className="input" required value={form.geo} onChange={set("geo")} />
          </Field>
          <div className="grid grid-cols-2 gap-4">
            <Field label="Colores de marca">
              <input className="input" value={form.brand_colors} onChange={set("brand_colors")} placeholder="azul marino, dorado" />
            </Field>
            <Field label="Estilo">
              <input className="input" value={form.brand_style} onChange={set("brand_style")} placeholder="médico, premium" />
            </Field>
          </div>
          <ErrorBox error={run.error} />
          <button className="btn-primary w-full" disabled={run.isPending}>
            {run.isPending ? <Spinner label="Generando estrategia (≈30 s)…" /> : strategy ? "Regenerar estrategia" : "Generar estrategia"}
          </button>
        </form>

        <div className="space-y-6 lg:col-span-3">
          {!strategy && !run.isPending && (
            <div className="card grid h-full min-h-64 place-items-center text-center text-sm text-muted">
              La estrategia aparecerá aquí.
            </div>
          )}
          {strategy && (
            <>
              <div className="card">
                <div className="mb-4 flex items-center justify-between">
                  <h2 className="font-semibold">Estrategia</h2>
                  <span className="rounded-full bg-brand/15 px-3 py-1 text-xs font-semibold text-brand">
                    Confianza IA {strategy.ai_confidence_score.toFixed(1)}%
                  </span>
                </div>
                <dl className="grid grid-cols-2 gap-3 text-sm">
                  {[
                    ["Objetivo", setup?.optimization_goal],
                    ["Puja", setup?.bid_strategy],
                    ["Presupuesto/día", setup?.budget_daily != null ? `$${setup.budget_daily}` : undefined],
                    ["Geo", setup?.target_geo],
                    ["Formato", strategy.generative_creatives?.format],
                    ["Embudo", setup?.funnel_stages?.join(" → ")],
                  ].map(([k, v]) => (
                    <div key={k}>
                      <dt className="text-xs text-muted">{k}</dt>
                      <dd className="font-medium">{v || "—"}</dd>
                    </div>
                  ))}
                </dl>
              </div>

              <div className="card">
                <h2 className="mb-3 font-semibold">Copys sugeridos</h2>
                <div className="space-y-2">
                  {strategy.ad_copies.map((c, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => selectCopy(i)}
                      className={`block w-full rounded-lg border p-3 text-left text-sm ${selectedCopy === i ? "border-brand bg-brand/10" : "border-line hover:bg-white/5"}`}
                    >
                      {c}
                    </button>
                  ))}
                </div>
              </div>

              {matches.length > 0 && (
                <div className="card">
                  <h2 className="mb-3 font-semibold">Patrones ganadores similares</h2>
                  <ul className="space-y-1 text-sm text-muted">
                    {matches.map((m) => (
                      <li key={m.pattern_id}>
                        {m.format} · {m.visual_style} · CTR {m.ctr_score}% · similitud {(m.similarity * 100).toFixed(0)}%
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <button className="btn-primary" onClick={() => nav("/creatives")}>Continuar a creativos →</button>
            </>
          )}
        </div>
      </div>
    </>
  );
}
