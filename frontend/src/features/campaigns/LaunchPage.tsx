import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, queryKeys } from "../../lib/api";
import { useDraft } from "../../store/draft";
import { b64src, ErrorBox, Field, PageHeader, Spinner } from "../../components/ui";
import type { Platform } from "../../types/api";

const lines = (s: string) => s.split("\n").map((x) => x.trim()).filter(Boolean);

export default function LaunchPage() {
  const d = useDraft();
  const qc = useQueryClient();
  const copy = d.strategy && d.selectedCopy != null ? d.strategy.ad_copies[d.selectedCopy] : "";
  const image = d.selectedImage != null ? d.images[d.selectedImage] : null;

  const [platform, setPlatform] = useState<Platform>(d.brief?.platform ?? "META");
  const [f, setF] = useState({
    name: d.brief?.product_name ? `${d.brief.product_name} · AdQuantum` : "",
    budget: d.brief?.budget_daily_usd ?? 10,
    url: "",
    headline: d.brief?.product_name ?? "",
    body: copy,
    page_id: "",
    keywords: "",
    headlines: d.brief?.product_name ?? "",
    descriptions: copy,
  });
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((x) => ({ ...x, [k]: e.target.value }));

  const launch = useMutation({
    mutationFn: async () => {
      if (platform === "META") {
        const r = await api.launchMeta({
          name: f.name,
          budget_daily_usd: Number(f.budget),
          headline: f.headline,
          body_text: f.body,
          destination_url: f.url,
          page_id: f.page_id,
          image_b64: image?.image_b64,
          image_prompt_used: image?.prompt,
          ad_copy_used: f.body,
          db_pattern_reference: d.strategy?.db_reference,
          ai_confidence_score: d.strategy?.ai_confidence_score,
        });
        return `Campaña creada en Meta (ID ${r.campaign_id}), en pausa.`;
      }
      const r = await api.launchGoogle({
        name: f.name,
        budget_daily_usd: Number(f.budget),
        keywords: lines(f.keywords),
        headlines: lines(f.headlines),
        descriptions: lines(f.descriptions),
        final_url: f.url,
        ai_confidence_score: d.strategy?.ai_confidence_score,
      });
      return `Campaña de búsqueda creada en Google Ads (${r.keywords_added} keywords), en pausa.`;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.campaigns }),
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    launch.mutate();
  };

  return (
    <>
      <PageHeader title="Lanzar campaña" subtitle="La campaña se crea siempre en PAUSA. Actívala después de revisarla." />
      <div className="grid gap-6 lg:grid-cols-5">
        <form onSubmit={submit} className="card space-y-4 lg:col-span-3">
          <div className="flex gap-2">
            {(["META", "GOOGLE_ADS"] as Platform[]).map((p) => (
              <button type="button" key={p} onClick={() => setPlatform(p)} className={platform === p ? "btn-primary" : "btn-ghost"}>
                {p === "META" ? "Meta Ads" : "Google Ads"}
              </button>
            ))}
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <Field label="Nombre de la campaña"><input className="input" required value={f.name} onChange={set("name")} /></Field>
            <Field label="Presupuesto diario (USD)"><input className="input" type="number" min={1} step="0.5" required value={f.budget} onChange={set("budget")} /></Field>
          </div>
          <Field label="URL de destino"><input className="input" type="url" required value={f.url} onChange={set("url")} placeholder="https://wa.me/52… o tu landing" /></Field>

          {platform === "META" ? (
            <>
              <Field label="ID de página de Facebook"><input className="input" required value={f.page_id} onChange={set("page_id")} /></Field>
              <Field label="Título"><input className="input" required value={f.headline} onChange={set("headline")} /></Field>
              <Field label="Texto del anuncio"><textarea className="input min-h-28" required value={f.body} onChange={set("body")} /></Field>
            </>
          ) : (
            <>
              <Field label="Palabras clave" hint="Una por línea"><textarea className="input min-h-24" required value={f.keywords} onChange={set("keywords")} /></Field>
              <Field label="Títulos" hint="Uno por línea · máx. 30 caracteres c/u"><textarea className="input min-h-24" required value={f.headlines} onChange={set("headlines")} /></Field>
              <Field label="Descripciones" hint="Una por línea · máx. 90 caracteres c/u"><textarea className="input min-h-24" required value={f.descriptions} onChange={set("descriptions")} /></Field>
            </>
          )}

          <ErrorBox error={launch.error} />
          {launch.isSuccess && (
            <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
              {launch.data} <Link to="/dashboard" className="underline">Ver en dashboard</Link>
            </div>
          )}
          <button className="btn-primary" disabled={launch.isPending}>
            {launch.isPending ? <Spinner label="Creando campaña…" /> : "Crear campaña en pausa"}
          </button>
        </form>

        <div className="card space-y-3 lg:col-span-2">
          <div className="label">Vista previa</div>
          {platform === "META" ? (
            <div className="overflow-hidden rounded-xl border border-line bg-ink">
              {image ? <img src={b64src(image.image_b64)} alt="" className="aspect-square w-full object-cover" /> : <div className="grid aspect-square place-items-center text-xs text-muted">Sin imagen</div>}
              <div className="p-4">
                <div className="text-sm whitespace-pre-line">{f.body || "Texto del anuncio"}</div>
                <div className="mt-3 font-semibold">{f.headline || "Título"}</div>
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-line bg-ink p-4 text-sm">
              <div className="text-xs text-muted">Patrocinado · {f.url || "tusitio.com"}</div>
              <div className="mt-1 text-base text-sky-400">{lines(f.headlines).slice(0, 3).join(" | ") || "Título"}</div>
              <div className="mt-1 text-slate-300">{lines(f.descriptions)[0] || "Descripción"}</div>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
