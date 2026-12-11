import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useDraft } from "../../store/draft";
import { useSession } from "../../store/session";
import type { BriefRequest, CompetitorAd } from "../../types/api";
import { ErrorBox, Field, PageHeader, Spinner } from "../../components/ui";

const EXAMPLES = [
  "Quiero publicitar consultas de rodilla y lesiones deportivas en Mazatlán con citas por WhatsApp",
  "Quiero atraer pacientes para blanqueamiento dental e implantes en Guadalajara",
  "Quiero promocionar limpieza facial médica y tratamiento de manchas en Monterrey",
];

export default function BriefPage() {
  const me = useSession((s) => s.me);
  const { strategy, matches, competitorAds, adsLibrarySource, adsLibraryUrl, brief, setBriefResult, selectedCopy, selectCopy } = useDraft();
  const nav = useNavigate();

  const [mode, setMode] = useState<"auto" | "manual">("auto");
  const [magicPrompt, setMagicPrompt] = useState("");
  const [magicBudget, setMagicBudget] = useState<number>(brief?.budget_daily_usd ?? 20);
  const [magicCity, setMagicCity] = useState(me?.city ?? "");
  const [includeSpy, setIncludeSpy] = useState(true);
  const [spyOnlyResults, setSpyOnlyResults] = useState<CompetitorAd[] | null>(null);
  const [spyOnlySource, setSpyOnlySource] = useState<string | null>(null);
  const [spyOnlyUrl, setSpyOnlyUrl] = useState<string | null>(null);

  const [form, setForm] = useState<BriefRequest>(
    brief ?? {
      product_name: "",
      description: "",
      target_audience: "",
      budget_daily_usd: 20,
      geo: me?.city ? `LOCAL: ${me.city}, México` : "México",
      brand_colors: "",
      brand_style: "",
      include_ads_library: true,
    },
  );
  const set = (k: keyof BriefRequest) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [k]: k === "budget_daily_usd" ? Number(e.target.value) : e.target.value }));

  const autoRun = useMutation({
    mutationFn: () =>
      api.autoGenerateBrief({
        prompt: magicPrompt.trim(),
        budget_daily_usd: magicBudget > 0 ? magicBudget : undefined,
        geo: magicCity.trim() || undefined,
        include_ads_library: includeSpy,
      }),
    onSuccess: (r) => {
      setSpyOnlyResults(null);
      setBriefResult(
        r.generated_brief,
        r.strategy,
        r.vector_db_matches,
        r.competitor_ads ?? [],
        r.ads_library_source ?? null,
        r.ads_library_url ?? null,
      );
      setForm({
        product_name: r.generated_brief.product_name,
        description: r.generated_brief.description,
        target_audience: r.generated_brief.target_audience,
        budget_daily_usd: r.generated_brief.budget_daily_usd,
        geo: r.generated_brief.geo,
        brand_colors: r.generated_brief.brand_colors ?? "",
        brand_style: r.generated_brief.brand_style ?? "",
        include_ads_library: includeSpy,
      });
    },
  });

  const spyOnly = useMutation({
    mutationFn: () =>
      api.researchCompetitors({
        query: magicPrompt.trim() || form.product_name.trim() || me?.niche || "consulta médica",
        country: me?.country || "MX",
      }),
    onSuccess: (r) => {
      setSpyOnlyResults(r.competitor_ads);
      setSpyOnlySource(r.source);
      setSpyOnlyUrl(r.ads_library_url ?? null);
    },
  });

  const manualRun = useMutation({
    mutationFn: () =>
      api.processBrief({
        ...form,
        brand_colors: form.brand_colors || undefined,
        brand_style: form.brand_style || undefined,
        include_ads_library: includeSpy,
      }),
    onSuccess: (r) => {
      setSpyOnlyResults(null);
      setBriefResult(form, r.strategy, r.vector_db_matches, r.competitor_ads ?? [], r.ads_library_source ?? null);
    },
  });

  const submitAuto = (e: FormEvent) => {
    e.preventDefault();
    if (magicPrompt.trim().length < 5) return;
    autoRun.mutate();
  };

  const submitManual = (e: FormEvent) => {
    e.preventDefault();
    manualRun.mutate();
  };

  const setup = strategy?.automated_campaign_setup;
  const targeting = strategy?.meta_targeting_plan;
  const compliance = strategy?.compliance;
  const forecast = strategy?.kpi_forecast;
  const expectedScenario = forecast?.scenarios?.find((s) => s.scenario.toLowerCase().includes("esperado")) ?? forecast?.scenarios?.[1];
  const visibleCompetitors = spyOnlyResults ?? competitorAds;
  const activeSource = spyOnlyResults ? spyOnlySource : adsLibrarySource;
  const activeAdsLibUrl = spyOnlyResults ? spyOnlyUrl : adsLibraryUrl;
  const isBusy = autoRun.isPending || manualRun.isPending;

  return (
    <>
      <PageHeader
        title="Estrategia IA · Meta Ads"
        subtitle="Solo dime qué quieres publicitar. AdQuantum genera tu brief, espía anuncios ganadores en Meta Ads Library y arma la segmentación automática."
        action={
          <div className="flex gap-2">
            <button type="button" onClick={() => setMode("auto")} className={mode === "auto" ? "btn-primary" : "btn-ghost"}>
              ✨ Modo Mágico (1 frase)
            </button>
            <button type="button" onClick={() => setMode("manual")} className={mode === "manual" ? "btn-primary" : "btn-ghost"}>
              Manual avanzado
            </button>
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-5">
        {mode === "auto" ? (
          <form onSubmit={submitAuto} className="card space-y-4 lg:col-span-2">
            <div className="rounded-lg border border-brand/30 bg-brand/10 px-3.5 py-2.5 text-xs text-slate-200">
              No necesitas saber de marketing ni llenar formularios largos. Escribe en una frase qué vendes o qué servicio quieres promover.
            </div>

            <Field label="¿Qué quieres publicitar hoy?">
              <textarea
                className="input min-h-28"
                required
                minLength={5}
                value={magicPrompt}
                onChange={(e) => setMagicPrompt(e.target.value)}
                placeholder="Ej: Quiero publicitar consultas de rodilla y lesiones deportivas en Mazatlán para agendar citas por WhatsApp…"
              />
            </Field>

            <div className="flex flex-wrap gap-1.5">
              {EXAMPLES.map((ex, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => setMagicPrompt(ex)}
                  className="rounded-md border border-line bg-white/5 px-2.5 py-1 text-left text-[11px] text-slate-300 hover:border-brand/60 hover:text-white"
                >
                  💡 Ejemplo {i + 1}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-2 gap-4">
              <Field label="Presupuesto diario (USD)" hint="Sugerido: $15–$35 USD">
                <input
                  className="input"
                  type="number"
                  min={2}
                  step="1"
                  value={magicBudget}
                  onChange={(e) => setMagicBudget(Number(e.target.value))}
                />
              </Field>
              <Field label="Ciudad (opcional)" hint="Se detecta automáticamente si la escribes">
                <input className="input" value={magicCity} onChange={(e) => setMagicCity(e.target.value)} placeholder="Mazatlán" />
              </Field>
            </div>

            <label className="flex items-center gap-2.5 rounded-lg border border-line bg-white/[0.02] px-3 py-2.5 text-xs text-slate-200">
              <input
                type="checkbox"
                checked={includeSpy}
                onChange={(e) => setIncludeSpy(e.target.checked)}
                className="h-4 w-4 accent-brand"
              />
              <span>Analizar anuncios ganadores en vivo en Meta Ads Library</span>
            </label>

            <ErrorBox error={autoRun.error || spyOnly.error} />

            <div className="space-y-2">
              <button className="btn-primary w-full" disabled={isBusy || magicPrompt.trim().length < 5}>
                {autoRun.isPending ? (
                  <Spinner label="Creando brief, espiando Meta y segmentando…" />
                ) : strategy ? (
                  "✨ Regenerar estrategia completa"
                ) : (
                  "✨ Crear brief y estrategia automática"
                )}
              </button>
              <button
                type="button"
                className="btn-ghost w-full text-xs"
                disabled={spyOnly.isPending || isBusy}
                onClick={() => spyOnly.mutate()}
              >
                {spyOnly.isPending ? <Spinner label="Buscando en Meta Ads Library…" /> : "🔍 Solo espiar anuncios ganadores en Meta Ads Library"}
              </button>
            </div>
          </form>
        ) : (
          <form onSubmit={submitManual} className="card space-y-4 lg:col-span-2">
            <Field label="Producto o servicio">
              <input className="input" required value={form.product_name} onChange={set("product_name")} placeholder="Consulta de traumatología" />
            </Field>
            <Field label="Descripción">
              <textarea className="input min-h-24" required value={form.description} onChange={set("description")} placeholder="Qué incluye, diferenciales…" />
            </Field>
            <Field label="Público objetivo">
              <input className="input" required value={form.target_audience} onChange={set("target_audience")} placeholder="Adultos 30-65 años en Mazatlán" />
            </Field>
            <div className="grid grid-cols-2 gap-4">
              <Field label="Presupuesto diario (USD)">
                <input className="input" type="number" min={1} step="0.5" required value={form.budget_daily_usd} onChange={set("budget_daily_usd")} />
              </Field>
              <Field label="Ubicación">
                <input className="input" required value={form.geo} onChange={set("geo")} />
              </Field>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <Field label="Colores de marca">
                <input className="input" value={form.brand_colors} onChange={set("brand_colors")} placeholder="azul marino, blanco" />
              </Field>
              <Field label="Estilo">
                <input className="input" value={form.brand_style} onChange={set("brand_style")} placeholder="médico, confiable" />
              </Field>
            </div>
            <ErrorBox error={manualRun.error} />
            <button className="btn-primary w-full" disabled={isBusy}>
              {manualRun.isPending ? <Spinner label="Generando estrategia Meta Ads…" /> : strategy ? "Regenerar estrategia" : "Generar estrategia"}
            </button>
          </form>
        )}

        <div className="space-y-5 lg:col-span-3">
          {!strategy && !visibleCompetitors.length && !isBusy && (
            <div className="card grid h-full min-h-64 place-items-center p-8 text-center text-sm text-muted">
              <div className="max-w-md space-y-2">
                <div className="text-base font-semibold text-slate-200">Tu estrategia Meta Ads aparecerá aquí</div>
                <p>
                  Escribe qué quieres publicitar y AdQuantum analizará la competencia en Meta Ads Library, armará tu brief profesional,
                  generará la segmentación automática y redactará 3 anuncios ganadores listos para lanzar.
                </p>
              </div>
            </div>
          )}

          {visibleCompetitors.length > 0 && (
            <div className="card space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-semibold">🔍 Anuncios ganadores detectados</h2>
                <div className="flex items-center gap-2">
                  <span className="rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
                    {activeSource === "meta_ads_library" ? "En vivo · Meta Ads Library" : "Inteligencia Virtuoso Vector DB"}
                  </span>
                  {activeAdsLibUrl && (
                    <a
                      href={activeAdsLibUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="rounded-full border border-sky-500/40 bg-sky-500/10 px-2.5 py-0.5 text-[11px] font-medium text-sky-300 hover:bg-sky-500/20"
                    >
                      Ver en Meta Ads Library ↗
                    </a>
                  )}
                </div>
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                {visibleCompetitors.slice(0, 4).map((ad) => (
                  <div key={ad.id} className="rounded-lg border border-line bg-white/[0.02] p-3 text-xs space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate font-semibold text-slate-100">{ad.page_name}</span>
                      <span className="shrink-0 rounded bg-white/10 px-1.5 py-0.5 text-[10px] text-slate-300">
                        {ad.format} · {ad.days_running}d
                      </span>
                    </div>
                    <p className="line-clamp-3 text-slate-400">{ad.copy_excerpt}</p>
                    <div className="flex items-center justify-between pt-1 text-[11px]">
                      <span className="text-brand">Score ganador {ad.ctr_score}/10</span>
                      {ad.snapshot_url && (
                        <a
                          href={ad.snapshot_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-sky-400 hover:underline"
                        >
                          Ver en Meta ↗
                        </a>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {strategy && (
            <>
              <div className="card space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-semibold">Estrategia Meta Ads generada</h2>
                    {brief?.product_name && <p className="text-xs text-muted">{brief.product_name}</p>}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <span className="rounded-full bg-brand/15 px-3 py-1 text-xs font-semibold text-brand">
                      Confianza IA {strategy.ai_confidence_score.toFixed(1)}%
                    </span>
                    {compliance && (
                      <span
                        className={`rounded-full border px-3 py-1 text-xs font-semibold ${
                          compliance.status === "APPROVED"
                            ? "border-emerald-500/30 bg-emerald-500/15 text-emerald-300"
                            : compliance.status === "WARNING"
                              ? "border-amber-500/30 bg-amber-500/15 text-amber-300"
                              : "border-red-500/30 bg-red-500/15 text-red-300"
                        }`}
                      >
                        COFEPRIS / Meta {compliance.score}/100
                      </span>
                    )}
                  </div>
                </div>

                {strategy.strategic_rationale && (
                  <p className="rounded-lg bg-white/[0.03] p-3 text-xs leading-relaxed text-slate-300">{strategy.strategic_rationale}</p>
                )}

                <dl className="grid grid-cols-2 gap-3 text-sm md:grid-cols-3">
                  {[
                    ["Objetivo Meta", setup?.objective || setup?.optimization_goal],
                    ["Presupuesto/día", setup?.budget_daily != null ? `$${setup.budget_daily} USD` : undefined],
                    ["Embudo", setup?.funnel_stages?.join(" → ")],
                    ["Destino sugerido", targeting?.destination_recommendation === "WEBSITE" ? "Sitio Web" : "Click a WhatsApp"],
                    ["Leads est. / 30d", expectedScenario ? `~${expectedScenario.estimated_leads} leads` : undefined],
                    ["CPL esperado", expectedScenario ? `$${expectedScenario.estimated_cpl_usd.toFixed(2)} USD` : undefined],
                  ].map(([k, v]) => (
                    <div key={String(k)}>
                      <dt className="text-xs text-muted">{k}</dt>
                      <dd className="font-medium">{v || "—"}</dd>
                    </div>
                  ))}
                </dl>
              </div>

              {targeting && (
                <div className="card space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="font-semibold">🎯 Segmentación automática lista para Meta</h2>
                    <span className="text-xs text-emerald-300">Se precarga en Lanzar</span>
                  </div>
                  <div className="grid grid-cols-2 gap-3 text-xs md:grid-cols-4">
                    <div>
                      <div className="text-muted">Ubicación</div>
                      <div className="font-medium text-slate-100">
                        {targeting.city_name || setup?.target_geo || "México"}
                        {targeting.city_key ? ` (ID ${targeting.city_key})` : ""}
                      </div>
                    </div>
                    <div>
                      <div className="text-muted">Radio</div>
                      <div className="font-medium text-slate-100">{Math.max(17, targeting.geo_radius_km)} km</div>
                    </div>
                    <div>
                      <div className="text-muted">Edad</div>
                      <div className="font-medium text-slate-100">
                        {targeting.age_min} – {targeting.age_max} años
                      </div>
                    </div>
                    <div>
                      <div className="text-muted">Ubicaciones</div>
                      <div className="font-medium text-slate-100">{targeting.placements.join(", ")}</div>
                    </div>
                  </div>
                  {targeting.suggested_interests.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {targeting.suggested_interests.map((interest, idx) => (
                        <span key={idx} className="rounded-full border border-line bg-white/5 px-2.5 py-0.5 text-xs text-slate-200">
                          {interest}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )}

              <div className="card space-y-3">
                <h2 className="font-semibold">✍️ Copys ganadores sugeridos (elige 1)</h2>
                <div className="space-y-2">
                  {(strategy.ad_copy_variants?.length
                    ? strategy.ad_copy_variants
                    : strategy.ad_copies.map((c, idx) => ({
                        angle: `Opción ${idx + 1}`,
                        framework: "AIDA",
                        headline: brief?.product_name ?? "Anuncio Meta",
                        primary_text: c,
                        cta: "WHATSAPP_MESSAGE",
                      }))
                  ).map((v, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => selectCopy(i)}
                      className={`block w-full rounded-lg border p-3 text-left text-sm transition ${
                        selectedCopy === i ? "border-brand bg-brand/10" : "border-line hover:bg-white/5"
                      }`}
                    >
                      <div className="mb-1 flex items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-brand">
                          {v.angle} · {v.framework}
                        </span>
                        <span className="text-muted">{v.headline}</span>
                      </div>
                      <div className="whitespace-pre-line text-slate-200">{v.primary_text}</div>
                    </button>
                  ))}
                </div>
              </div>

              {matches.length > 0 && (
                <div className="card">
                  <h2 className="mb-2 text-sm font-semibold">Patrones históricos en Vector DB</h2>
                  <ul className="space-y-1 text-xs text-muted">
                    {matches.map((m) => (
                      <li key={m.pattern_id}>
                        {m.format} · {m.visual_style} · Score {m.ctr_score}/10 · similitud {(m.similarity * 100).toFixed(0)}%
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="flex flex-wrap gap-3">
                <button className="btn-primary" onClick={() => nav("/creatives")}>
                  Continuar a Creativos IA →
                </button>
                <button className="btn-ghost" onClick={() => nav("/launch")}>
                  Saltar directo a Lanzar Meta →
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </>
  );
}
