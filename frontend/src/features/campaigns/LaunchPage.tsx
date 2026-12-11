import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, queryKeys } from "../../lib/api";
import { useDraft } from "../../store/draft";
import { useSession } from "../../store/session";
import type { MetaCityMatch } from "../../types/api";
import { b64src, ErrorBox, Field, PageHeader, Spinner } from "../../components/ui";

export default function LaunchPage() {
  const me = useSession((s) => s.me);
  const d = useDraft();
  const qc = useQueryClient();

  const selectedVariant =
    d.strategy?.ad_copy_variants && d.selectedCopy != null ? d.strategy.ad_copy_variants[d.selectedCopy] : null;
  const copy = selectedVariant?.primary_text ?? (d.strategy && d.selectedCopy != null ? d.strategy.ad_copies[d.selectedCopy] : "");
  const image = d.selectedImage != null ? d.images[d.selectedImage] : d.referenceB64 ? { prompt: "Referencia subida", image_b64: d.referenceB64 } : null;
  const targeting = d.strategy?.meta_targeting_plan;

  const defaultWa = me?.whatsapp_number
    ? `https://wa.me/${me.whatsapp_number.replace(/[^0-9]/g, "")}`
    : "https://api.whatsapp.com/send";

  const [destType, setDestType] = useState<"WHATSAPP" | "WEBSITE">(
    targeting?.destination_recommendation === "WEBSITE" ? "WEBSITE" : "WHATSAPP",
  );
  const [cityQuery, setCityQuery] = useState(targeting?.city_name ?? me?.city ?? "");
  const [cityResults, setCityResults] = useState<MetaCityMatch[]>([]);

  const [f, setF] = useState({
    name: d.brief?.product_name ? `${d.brief.product_name} · AdQuantum` : "",
    budget: d.brief?.budget_daily_usd ?? 20,
    url: destType === "WHATSAPP" ? defaultWa : "",
    whatsapp: me?.whatsapp_number ?? "",
    page_id: me?.meta_page_id ?? "",
    headline: selectedVariant?.headline ?? d.brief?.product_name ?? "",
    body: copy,
    city_key: targeting?.city_key ?? "",
    city_radius_km: Math.max(17, targeting?.geo_radius_km ?? 20),
    age_min: targeting?.age_min ?? 25,
    age_max: targeting?.age_max ?? 65,
  });

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((x) => ({ ...x, [k]: e.target.value }));

  const searchCity = useMutation({
    mutationFn: () => api.searchMetaCities(cityQuery.trim(), me?.country || "MX"),
    onSuccess: (r) => setCityResults(r.cities),
  });

  const launch = useMutation({
    mutationFn: async () => {
      const r = await api.launchMeta({
        name: f.name,
        budget_daily_usd: Number(f.budget),
        headline: f.headline,
        body_text: f.body,
        destination_url: f.url || defaultWa,
        destination_type: destType,
        whatsapp_phone_number: destType === "WHATSAPP" ? f.whatsapp || undefined : undefined,
        page_id: f.page_id,
        city_key: f.city_key || undefined,
        city_radius_km: Math.max(17, Number(f.city_radius_km) || 20),
        age_min: Number(f.age_min) || 25,
        age_max: Number(f.age_max) || 65,
        special_ad_categories: d.strategy?.automated_campaign_setup?.special_ad_categories ?? [],
        image_b64: image?.image_b64,
        image_prompt_used: image?.prompt,
        ad_copy_used: f.body,
        db_pattern_reference: d.strategy?.db_reference,
        ai_confidence_score: d.strategy?.ai_confidence_score,
      });
      return `Campaña creada en Meta Ads (ID ${r.campaign_id}) en estado PAUSA para tu revisión.`;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.campaigns }),
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    launch.mutate();
  };

  return (
    <>
      <PageHeader
        title="Lanzar campaña en Meta Ads"
        subtitle="Siempre se crea en PAUSA para proteger tu presupuesto. La segmentación automática ya viene prellenada."
      />
      <div className="grid gap-6 lg:grid-cols-5">
        <form onSubmit={submit} className="card space-y-4 lg:col-span-3">
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => {
                setDestType("WHATSAPP");
                if (!f.url) setF((x) => ({ ...x, url: defaultWa }));
              }}
              className={destType === "WHATSAPP" ? "btn-primary" : "btn-ghost"}
            >
              💬 Click a WhatsApp (Recomendado)
            </button>
            <button type="button" onClick={() => setDestType("WEBSITE")} className={destType === "WEBSITE" ? "btn-primary" : "btn-ghost"}>
              🌐 Sitio Web / Landing
            </button>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <Field label="Nombre de la campaña">
              <input className="input" required value={f.name} onChange={set("name")} placeholder="Campaña Meta · AdQuantum" />
            </Field>
            <Field label="Presupuesto diario" hint="En la moneda de tu cuenta Meta (ej. MXN o USD)">
              <input className="input" type="number" min={1} step="0.5" required value={f.budget} onChange={set("budget")} />
            </Field>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <Field label="ID de Página de Facebook" hint="Requerido por Meta para publicar el anuncio">
              <input className="input" required value={f.page_id} onChange={set("page_id")} placeholder="581025721767019" />
            </Field>
            {destType === "WHATSAPP" ? (
              <Field label="Número de WhatsApp (con lada)" hint="Ej: 5216692131648">
                <input className="input" value={f.whatsapp} onChange={set("whatsapp")} placeholder="5216692131648" />
              </Field>
            ) : (
              <Field label="URL de destino">
                <input className="input" type="url" required value={f.url} onChange={set("url")} placeholder="https://tusitio.com" />
              </Field>
            )}
          </div>

          <div className="rounded-xl border border-line bg-white/[0.02] p-4 space-y-3">
            <div className="text-xs font-semibold uppercase tracking-wide text-brand">Segmentación automática Meta Ads</div>
            <div className="flex gap-2">
              <input
                className="input flex-1"
                value={cityQuery}
                onChange={(e) => setCityQuery(e.target.value)}
                placeholder="Buscar ciudad en Meta (ej. Mazatlán, Guadalajara)"
              />
              <button
                type="button"
                className="btn-ghost shrink-0"
                disabled={searchCity.isPending || !cityQuery.trim()}
                onClick={() => searchCity.mutate()}
              >
                {searchCity.isPending ? "…" : "Buscar ciudad"}
              </button>
            </div>
            {cityResults.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {cityResults.map((c) => (
                  <button
                    key={c.key}
                    type="button"
                    onClick={() => {
                      setF((x) => ({ ...x, city_key: c.key }));
                      setCityQuery(`${c.name}${c.region ? `, ${c.region}` : ""}`);
                      setCityResults([]);
                    }}
                    className="rounded-md border border-brand/40 bg-brand/10 px-2.5 py-1 text-xs text-slate-100 hover:bg-brand/20"
                  >
                    📍 {c.name}
                    {c.region ? `, ${c.region}` : ""} (ID {c.key})
                  </button>
                ))}
              </div>
            )}
            <div className="grid grid-cols-3 gap-3">
              <Field label="Meta City Key">
                <input className="input" value={f.city_key} onChange={set("city_key")} placeholder="1535012" />
              </Field>
              <Field label="Radio (km)" hint="Mínimo 17 km">
                <input className="input" type="number" min={17} max={80} value={f.city_radius_km} onChange={set("city_radius_km")} />
              </Field>
              <Field label="Edades">
                <div className="flex items-center gap-1.5">
                  <input className="input" type="number" min={18} max={65} value={f.age_min} onChange={set("age_min")} />
                  <span className="text-muted">–</span>
                  <input className="input" type="number" min={18} max={65} value={f.age_max} onChange={set("age_max")} />
                </div>
              </Field>
            </div>
          </div>

          <Field label="Titular del anuncio">
            <input className="input" required value={f.headline} onChange={set("headline")} />
          </Field>
          <Field label="Texto principal del anuncio">
            <textarea className="input min-h-28" required value={f.body} onChange={set("body")} />
          </Field>

          <ErrorBox error={launch.error} />
          {launch.isSuccess && (
            <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
              {launch.data}{" "}
              <Link to="/dashboard" className="underline">
                Ver en Dashboard
              </Link>
            </div>
          )}
          <button className="btn-primary" disabled={launch.isPending}>
            {launch.isPending ? <Spinner label="Creando campaña en Meta Ads…" /> : "🚀 Crear campaña Meta en PAUSA"}
          </button>
        </form>

        <div className="space-y-4 lg:col-span-2">
          <div className="card space-y-3">
            <div className="label">Vista previa Meta Feed</div>
            <div className="overflow-hidden rounded-xl border border-line bg-ink">
              {image ? (
                <img src={b64src(image.image_b64)} alt="" className="aspect-[4/5] w-full object-cover" />
              ) : (
                <div className="grid aspect-square place-items-center text-xs text-muted">Sin imagen seleccionada</div>
              )}
              <div className="p-4 space-y-2">
                <div className="text-sm whitespace-pre-line">{f.body || "Texto del anuncio"}</div>
                <div className="flex items-center justify-between border-t border-line pt-3">
                  <div className="font-semibold text-sm">{f.headline || "Titular del anuncio"}</div>
                  <span className="rounded-md bg-brand/20 px-2.5 py-1 text-xs font-semibold text-brand">
                    {destType === "WHATSAPP" ? "WhatsApp" : "Más info"}
                  </span>
                </div>
              </div>
            </div>
          </div>

          <div className="card text-xs text-muted space-y-1">
            <div className="font-semibold text-slate-200">¿Necesitas Google Ads?</div>
            <p>
              AdQuantum está especializado al 100% en Meta Ads. Google Ads está disponible como servicio exclusivo operado por especialistas de{" "}
              <strong className="text-slate-100">Virtuoso Growth Marketing</strong>.
            </p>
          </div>
        </div>
      </div>
    </>
  );
}
