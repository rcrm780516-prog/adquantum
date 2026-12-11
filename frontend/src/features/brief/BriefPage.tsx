import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, queryKeys } from "../../lib/api";
import { useSession } from "../../store/session";
import type { CampaignStrategy, CompetitorAd, GeoLocationResult, ImageProvider } from "../../types/api";
import { GeoTargetingMap, type MapGeoPin } from "../../components/GeoTargetingMap";
import { b64src, ErrorBox, Field, PageHeader, Spinner } from "../../components/ui";
import {
  GOAL_OPTIONS,
  QUICK_COUNTRIES,
  QUICK_LOCAL_CITIES,
  SECTOR_PRESETS,
  getSectorPreset,
  type CampaignGoalKey,
  type GeoScope,
} from "./sectorPresets";

const STEPS = [
  { num: 1, title: "Negocio y objetivo" },
  { num: 2, title: "Mapa y audiencia IA" },
  { num: 3, title: "Presupuesto" },
  { num: 4, title: "Creativo" },
  { num: 5, title: "Lanzar" },
] as const;

const BUDGET_PRESETS_USD = [
  { usd: 5, label: "$100 MXN", sub: "~$5 USD / día" },
  { usd: 12, label: "$250 MXN", sub: "~$12 USD / día" },
  { usd: 25, label: "$500 MXN", sub: "~$25 USD / día · Recomendado" },
  { usd: 50, label: "$1,000 MXN", sub: "~$50 USD / día" },
];

export default function BriefPage() {
  const me = useSession((s) => s.me);
  const qc = useQueryClient();
  const [searchParams] = useSearchParams();

  const initialGoal = (searchParams.get("goal")?.toUpperCase() as CampaignGoalKey) || "WHATSAPP";
  const initialSector = getSectorPreset(me?.niche);

  const [step, setStep] = useState<number>(1);

  // Paso 1: Negocio + Sector + Objetivo
  const [whatToAdvertise, setWhatToAdvertise] = useState("");
  const [sectorKey, setSectorKey] = useState(initialSector.key);
  const [goal, setGoal] = useState<CampaignGoalKey>(
    GOAL_OPTIONS.some((g) => g.key === initialGoal) ? initialGoal : initialSector.recommendedGoal,
  );

  // Paso 2: Mapa interactivo + Segmentación predictiva automática
  const [geoScope, setGeoScope] = useState<GeoScope>("LOCAL");
  const [geoQuery, setGeoQuery] = useState("");
  const [geoSearchResults, setGeoSearchResults] = useState<GeoLocationResult[]>([]);
  const [selectedPins, setSelectedPins] = useState<MapGeoPin[]>([QUICK_LOCAL_CITIES[0]]);
  const [ageMin, setAgeMin] = useState(initialSector.ageMin);
  const [ageMax, setAgeMax] = useState(initialSector.ageMax);
  const [genders, setGenders] = useState<number[]>(initialSector.genders);
  const [interests, setInterests] = useState<string[]>(initialSector.interests);

  // Paso 3: Presupuesto diario
  const [budgetDailyUsd, setBudgetDailyUsd] = useState<number>(25);

  // Paso 4: Creativo (Subir propio o Crear con IA)
  const [creativeMode, setCreativeMode] = useState<"ai" | "upload">("ai");
  const [aiImageProvider, setAiImageProvider] = useState<ImageProvider>("auto");
  const [uploadedB64, setUploadedB64] = useState<string | null>(null);
  const [aiImages, setAiImages] = useState<{ prompt: string; image_b64: string }[]>([]);
  const [selectedAiImageIdx, setSelectedAiImageIdx] = useState<number>(0);
  const [strategy, setStrategy] = useState<CampaignStrategy | null>(null);
  const [competitorAds, setCompetitorAds] = useState<CompetitorAd[]>([]);
  const [adsLibraryUrl, setAdsLibraryUrl] = useState<string | null>(null);
  const [selectedCopyIdx, setSelectedCopyIdx] = useState<number>(0);
  const [headline, setHeadline] = useState("");
  const [bodyText, setBodyText] = useState("");

  // Paso 5: Datos de publicación Meta (precargados del perfil)
  const [pageId, setPageId] = useState(me?.meta_page_id ?? "");
  const [whatsappNumber, setWhatsappNumber] = useState(me?.whatsapp_number ?? "");
  const [destinationUrl, setDestinationUrl] = useState(
    me?.whatsapp_number ? `https://wa.me/${me.whatsapp_number.replace(/[^0-9]/g, "")}` : "https://api.whatsapp.com/send",
  );

  const sectorPreset = useMemo(() => getSectorPreset(sectorKey), [sectorKey]);
  const activeGoalObj = useMemo(() => GOAL_OPTIONS.find((g) => g.key === goal) ?? GOAL_OPTIONS[0], [goal]);

  const applySectorPrediction = (nextKey: string) => {
    setSectorKey(nextKey);
    const p = getSectorPreset(nextKey);
    setAgeMin(p.ageMin);
    setAgeMax(p.ageMax);
    setGenders(p.genders);
    setInterests(p.interests);
  };

  const switchGeoScope = (nextScope: GeoScope) => {
    setGeoScope(nextScope);
    setGeoSearchResults([]);
    if (nextScope === "LOCAL") {
      const localPins = selectedPins.filter((p) => p.kind !== "country");
      setSelectedPins(localPins.length ? localPins : [QUICK_LOCAL_CITIES[0]]);
    } else if (nextScope === "NATIONAL") {
      setSelectedPins([QUICK_COUNTRIES[0]]);
    } else {
      setSelectedPins([QUICK_COUNTRIES[0], QUICK_COUNTRIES[1], QUICK_COUNTRIES[2]]);
    }
  };

  const addPin = (pin: MapGeoPin) => {
    setSelectedPins((prev) => {
      if (geoScope === "NATIONAL") return [pin];
      if (prev.some((x) => x.id === pin.id)) return prev;
      return [...prev, pin];
    });
  };

  const removePin = (id: string) => {
    setSelectedPins((prev) => prev.filter((p) => p.id !== id));
  };

  const updatePinRadius = (id: string, radius: number) => {
    setSelectedPins((prev) => prev.map((p) => (p.id === id ? { ...p, radius_km: radius } : p)));
  };

  const handleMapClick = (lat: number, lng: number) => {
    if (geoScope !== "LOCAL") return;
    const pin: MapGeoPin = {
      id: `pin_${lat}_${lng}`,
      name: `Zona marcada (${lat.toFixed(3)}, ${lng.toFixed(3)})`,
      label: `Colonia / Zona en mapa (${lat.toFixed(3)}, ${lng.toFixed(3)})`,
      kind: "colonia",
      country_code: me?.country || "MX",
      latitude: lat,
      longitude: lng,
      radius_km: 5,
    };
    addPin(pin);
  };

  const geoSummaryText = useMemo(() => {
    if (!selectedPins.length) return "México";
    if (geoScope === "LOCAL") return `LOCAL: ${selectedPins.map((p) => p.label).join(" + ")}`;
    return selectedPins.map((p) => p.name).join(", ");
  }, [geoScope, selectedPins]);

  // Búsqueda de países, ciudades y colonias
  const searchGeo = useMutation({
    mutationFn: () =>
      api.searchGeoLocations(geoQuery.trim(), geoScope === "LOCAL" ? (me?.country || "MX") : undefined),
    onSuccess: (r) => setGeoSearchResults(r.locations),
  });

  // Subir creativo propio
  const uploadCreative = useMutation({
    mutationFn: (file: File) => api.uploadReference(file),
    onSuccess: (r) => {
      setUploadedB64(r.image_b64);
      setCreativeMode("upload");
    },
  });

  // Generar estrategia predictiva + copys + espía Meta Ads Library con IA
  const predictCampaign = useMutation({
    mutationFn: () =>
      api.autoGenerateBrief({
        prompt: `${whatToAdvertise.trim()} (Sector: ${sectorPreset.label}, Objetivo: ${activeGoalObj.title}, Ubicación: ${geoSummaryText})`,
        budget_daily_usd: budgetDailyUsd,
        geo: geoSummaryText,
        niche: sectorKey,
        country: selectedPins[0]?.country_code || me?.country || "MX",
        include_ads_library: true,
      }),
    onSuccess: (r) => {
      setStrategy(r.strategy);
      setCompetitorAds(r.competitor_ads ?? []);
      setAdsLibraryUrl(r.ads_library_url ?? null);
      const t = r.strategy.meta_targeting_plan;
      if (t) {
        setAgeMin(t.age_min);
        setAgeMax(t.age_max);
        if (t.genders?.length) setGenders(t.genders);
        if (t.suggested_interests?.length) setInterests(t.suggested_interests);
      }
      const firstVariant = r.strategy.ad_copy_variants?.[0];
      setSelectedCopyIdx(0);
      setHeadline(firstVariant?.headline ?? whatToAdvertise.trim().slice(0, 45));
      setBodyText(firstVariant?.primary_text ?? r.strategy.ad_copies[0] ?? "");
    },
  });

  // Generar imagen con IA (ChatGPT / Gemini)
  const generateAiCreative = useMutation({
    mutationFn: () => {
      const prompt =
        strategy?.image_prompts?.[0] ||
        `High converting luxury commercial Meta Ads photography 4:5 vertical for ${whatToAdvertise.trim()}, ${sectorPreset.label}, clean editorial lighting, 8k, no text, no watermark`;
      return api.generateCreatives({
        image_prompts: [prompt],
        reference_image_b64: uploadedB64 ?? undefined,
        aspect_ratios: ["4:5"],
        provider: aiImageProvider,
      });
    },
    onSuccess: (r) => {
      const ok = r.creatives.flatMap((c) => (c.status === "success" ? [{ prompt: c.prompt, image_b64: c.image_b64 }] : []));
      if (ok.length) {
        setAiImages(ok);
        setSelectedAiImageIdx(0);
      }
    },
  });

  const activeImageB64 =
    creativeMode === "upload" ? uploadedB64 : aiImages[selectedAiImageIdx]?.image_b64 ?? uploadedB64;

  // Lanzar campaña en Meta Ads (siempre en PAUSA)
  const launchCampaign = useMutation({
    mutationFn: async () => {
      const isWa = goal === "WHATSAPP" || goal === "ENGAGEMENT";
      const customPins =
        geoScope === "LOCAL"
          ? selectedPins
              .filter((p) => p.kind === "colonia" || !p.city_key)
              .map((p) => ({
                latitude: p.latitude,
                longitude: p.longitude,
                radius: p.kind === "colonia" ? Math.max(1, p.radius_km) : Math.max(17, p.radius_km),
                distance_unit: "kilometer",
                name: p.label,
              }))
          : [];
      const firstCityPin = geoScope === "LOCAL" ? selectedPins.find((p) => p.kind === "city" && p.city_key) : undefined;
      const countries =
        geoScope === "LOCAL"
          ? [selectedPins[0]?.country_code || "MX"]
          : Array.from(new Set(selectedPins.map((p) => p.country_code)));

      const r = await api.launchMeta({
        name: `${whatToAdvertise.trim().slice(0, 42)} · Ads Quantum`,
        budget_daily_usd: budgetDailyUsd,
        headline: headline.trim() || whatToAdvertise.trim().slice(0, 45),
        body_text: bodyText.trim() || `Descubre ${whatToAdvertise.trim()}. Contáctanos hoy mismo para más información.`,
        destination_url: isWa
          ? whatsappNumber
            ? `https://wa.me/${whatsappNumber.replace(/[^0-9]/g, "")}`
            : destinationUrl || "https://api.whatsapp.com/send"
          : destinationUrl || "https://virtuosomkt.com",
        destination_type: isWa ? "WHATSAPP" : "WEBSITE",
        campaign_goal: goal,
        whatsapp_phone_number: isWa ? whatsappNumber || undefined : undefined,
        page_id: pageId.trim(),
        geo_scope: geoScope,
        countries,
        custom_locations: customPins.length ? customPins : undefined,
        city_key: !customPins.length ? firstCityPin?.city_key ?? undefined : undefined,
        city_radius_km: firstCityPin ? Math.max(17, firstCityPin.radius_km) : 20,
        age_min: ageMin,
        age_max: ageMax,
        genders,
        special_ad_categories: strategy?.automated_campaign_setup?.special_ad_categories ?? [],
        image_b64: activeImageB64 ?? undefined,
        image_prompt_used: strategy?.image_prompts?.[0],
        ad_copy_used: bodyText.trim(),
        db_pattern_reference: strategy?.db_reference,
        ai_confidence_score: strategy?.ai_confidence_score,
      });
      return r;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.campaigns }),
  });

  const dailyReachLow = Math.round(budgetDailyUsd * sectorPreset.estimatedReachPerUsd * 0.75);
  const dailyReachHigh = Math.round(budgetDailyUsd * sectorPreset.estimatedReachPerUsd * 1.35);
  const estMonthlyResults = Math.max(5, Math.round((budgetDailyUsd * 30) / sectorPreset.estimatedCplUsd));

  const goToCreativeStep = () => {
    setStep(4);
    if (!strategy && whatToAdvertise.trim().length >= 5 && !predictCampaign.isPending) {
      predictCampaign.mutate();
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Crear campaña predictiva"
        subtitle="Sin conocimientos técnicos de marketing. En 5 pasos sencillos Ads Quantum predice tu audiencia, diseña tu anuncio y lo deja listo en Meta."
      />

      {/* Barra visual de 5 pasos */}
      <div className="grid grid-cols-5 gap-2">
        {STEPS.map((s) => {
          const active = step === s.num;
          const done = step > s.num;
          return (
            <button
              key={s.num}
              type="button"
              onClick={() => setStep(s.num)}
              className={`flex items-center gap-2 rounded-xl border px-3 py-2.5 text-left transition ${
                active
                  ? "border-brand bg-brand/15 text-white"
                  : done
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
                    : "border-line bg-panel text-muted hover:border-brand/40"
              }`}
            >
              <span
                className={`grid h-6 w-6 shrink-0 place-items-center rounded-full text-xs font-bold ${
                  active ? "bg-brand text-ink" : done ? "bg-emerald-400 text-ink" : "bg-white/10 text-slate-300"
                }`}
              >
                {done ? "✓" : s.num}
              </span>
              <span className="hidden truncate text-xs font-medium sm:inline">{s.title}</span>
            </button>
          );
        })}
      </div>

      {/* PASO 1: QUÉ ANUNCIAS + SECTOR + OBJETIVO */}
      {step === 1 && (
        <div className="card space-y-6">
          <div className="grid gap-5 md:grid-cols-2">
            <Field label="1. ¿Qué producto o servicio quieres anunciar?">
              <textarea
                className="input min-h-24"
                value={whatToAdvertise}
                onChange={(e) => setWhatToAdvertise(e.target.value)}
                placeholder="Ej: Consultas de rodilla y lesiones deportivas en Mazatlán, o promoción de ortodoncia con valoración…"
              />
            </Field>
            <Field label="2. Tu sector (Ads Quantum predice audiencia e intereses automáticamente)">
              <div className="grid grid-cols-2 gap-2">
                {SECTOR_PRESETS.map((s) => (
                  <button
                    key={s.key}
                    type="button"
                    onClick={() => applySectorPrediction(s.key)}
                    className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-xs transition ${
                      sectorKey === s.key
                        ? "border-brand bg-brand/15 font-semibold text-white"
                        : "border-line bg-ink/50 text-slate-300 hover:border-brand/40"
                    }`}
                  >
                    <span>{s.icon}</span>
                    <span className="truncate">{s.label}</span>
                  </button>
                ))}
              </div>
            </Field>
          </div>

          <div className="space-y-2">
            <div className="label">3. ¿Qué resultado buscas con tu campaña?</div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {GOAL_OPTIONS.map((opt) => (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => setGoal(opt.key)}
                  className={`rounded-xl border p-4 text-left transition ${
                    goal === opt.key
                      ? "border-brand bg-brand/15 shadow-[0_0_0_1px_rgba(226,164,76,0.35)]"
                      : "border-line bg-ink/50 hover:border-brand/40"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xl">{opt.icon}</span>
                    <span className="rounded-full bg-white/5 px-2 py-0.5 text-[10px] text-muted">{opt.metaLabel}</span>
                  </div>
                  <div className="mt-2 font-semibold text-white">{opt.title}</div>
                  <p className="mt-1 text-xs text-muted">{opt.subtitle}</p>
                </button>
              ))}
            </div>
          </div>

          <div className="flex justify-end pt-2">
            <button
              type="button"
              className="btn-primary px-6"
              disabled={whatToAdvertise.trim().length < 4}
              onClick={() => setStep(2)}
            >
              Siguiente: Elegir zonas en el mapa →
            </button>
          </div>
        </div>
      )}

      {/* PASO 2: MAPA INTERACTIVO + LOCAL / NACIONAL / INTERNACIONAL + AUDIENCIA PREDICTIVA */}
      {step === 2 && (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="card space-y-4 lg:col-span-3">
            <div className="flex flex-wrap gap-2">
              {(
                [
                  ["LOCAL", "📍 Local (Ciudades y Colonias)"],
                  ["NATIONAL", "🇲🇽 Nacional (País)"],
                  ["INTERNATIONAL", "🌎 Internacional (Varios países)"],
                ] as const
              ).map(([k, lbl]) => (
                <button
                  key={k}
                  type="button"
                  onClick={() => switchGeoScope(k)}
                  className={geoScope === k ? "btn-primary text-xs" : "btn-ghost text-xs"}
                >
                  {lbl}
                </button>
              ))}
            </div>

            {geoScope === "LOCAL" ? (
              <div className="space-y-3">
                <div className="flex gap-2">
                  <input
                    className="input flex-1"
                    value={geoQuery}
                    onChange={(e) => setGeoQuery(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), geoQuery.trim().length >= 2 && searchGeo.mutate())}
                    placeholder="Busca ciudad o colonia (ej. Zona Dorada Mazatlán, Polanco CDMX, Providencia)…"
                  />
                  <button
                    type="button"
                    className="btn-primary shrink-0"
                    disabled={searchGeo.isPending || geoQuery.trim().length < 2}
                    onClick={() => searchGeo.mutate()}
                  >
                    {searchGeo.isPending ? <Spinner label="Buscando…" /> : "Buscar"}
                  </button>
                </div>

                {geoSearchResults.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 rounded-lg border border-brand/30 bg-brand/5 p-2.5">
                    {geoSearchResults.map((loc) => (
                      <button
                        key={loc.id}
                        type="button"
                        onClick={() => {
                          addPin({
                            id: loc.id,
                            name: loc.name,
                            label: loc.label,
                            kind: loc.kind,
                            country_code: loc.country_code,
                            latitude: loc.latitude,
                            longitude: loc.longitude,
                            radius_km: loc.default_radius_km,
                            city_key: loc.city_key,
                          });
                          setGeoSearchResults([]);
                          setGeoQuery("");
                        }}
                        className="rounded-md border border-brand/40 bg-ink px-2.5 py-1 text-xs text-slate-100 hover:bg-brand/20"
                      >
                        + {loc.kind === "colonia" ? "🏘️" : "🏙️"} {loc.label}
                      </button>
                    ))}
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-1.5 text-xs">
                  <span className="text-muted">Ciudades rápidas:</span>
                  {QUICK_LOCAL_CITIES.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => addPin(c)}
                      className="rounded-full border border-line bg-white/5 px-2.5 py-0.5 text-xs text-slate-300 hover:border-brand/50 hover:text-white"
                    >
                      + {c.name}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="space-y-2">
                <div className="text-xs text-muted">
                  {geoScope === "NATIONAL"
                    ? "Selecciona el país donde aparecerán tus anuncios:"
                    : "Activa todos los países donde quieras vender:"}
                </div>
                <div className="flex flex-wrap gap-2">
                  {QUICK_COUNTRIES.map((c) => {
                    const active = selectedPins.some((p) => p.id === c.id);
                    return (
                      <button
                        key={c.id}
                        type="button"
                        onClick={() => (active && geoScope === "INTERNATIONAL" ? removePin(c.id) : addPin(c))}
                        className={`rounded-full border px-3 py-1 text-xs transition ${
                          active
                            ? "border-brand bg-brand/20 font-semibold text-white"
                            : "border-line bg-ink text-slate-300 hover:border-brand/40"
                        }`}
                      >
                        {active ? "✓ " : "+ "}
                        {c.name}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {/* MAPA INTERACTIVO REAL */}
            <GeoTargetingMap scope={geoScope} pins={selectedPins} onMapClick={handleMapClick} />

            {/* Lista de ubicaciones seleccionadas con control de radio */}
            {selectedPins.length > 0 && (
              <div className="space-y-2">
                <div className="label">Zonas activas en el mapa ({selectedPins.length})</div>
                <div className="space-y-2">
                  {selectedPins.map((pin) => (
                    <div
                      key={pin.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-ink/70 px-3 py-2 text-xs"
                    >
                      <div>
                        <span className="font-semibold text-white">{pin.label}</span>
                        <span className="ml-2 rounded bg-brand/15 px-1.5 py-0.5 text-[10px] text-brand">
                          {pin.kind === "colonia" ? "Colonia / Pin" : pin.kind === "city" ? "Ciudad" : "País"}
                        </span>
                      </div>
                      <div className="flex items-center gap-3">
                        {pin.kind !== "country" && (
                          <label className="flex items-center gap-2 text-muted">
                            <span>Radio: {pin.radius_km} km</span>
                            <input
                              type="range"
                              min={pin.kind === "colonia" ? 2 : 17}
                              max={80}
                              value={pin.radius_km}
                              onChange={(e) => updatePinRadius(pin.id, Number(e.target.value))}
                              className="w-24 accent-brand"
                            />
                          </label>
                        )}
                        {selectedPins.length > 1 && (
                          <button type="button" onClick={() => removePin(pin.id)} className="text-muted hover:text-red-400">
                            ✕
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* PANEL DE SEGMENTACIÓN PREDICTIVA AUTOMÁTICA */}
          <div className="card flex flex-col justify-between space-y-5 lg:col-span-2">
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold text-white">✨ Audiencia predictiva IA</h2>
                <span className="rounded-full bg-brand/15 px-2.5 py-0.5 text-[11px] font-semibold text-brand">Automática</span>
              </div>
              <p className="text-xs text-muted">
                Calculada automáticamente por Ads Quantum para <strong className="text-slate-200">{sectorPreset.label}</strong>. No tienes que tocar nada, salvo que quieras ajustarlo:
              </p>

              <div className="grid grid-cols-2 gap-3">
                <Field label="Edad mínima">
                  <input
                    className="input"
                    type="number"
                    min={18}
                    max={65}
                    value={ageMin}
                    onChange={(e) => setAgeMin(Number(e.target.value))}
                  />
                </Field>
                <Field label="Edad máxima">
                  <input
                    className="input"
                    type="number"
                    min={18}
                    max={65}
                    value={ageMax}
                    onChange={(e) => setAgeMax(Number(e.target.value))}
                  />
                </Field>
              </div>

              <Field label="Sexo">
                <div className="grid grid-cols-3 gap-2">
                  {(
                    [
                      [[1, 2], "Todos"],
                      [[2], "Mujeres"],
                      [[1], "Hombres"],
                    ] as const
                  ).map(([val, lbl]) => {
                    const active = JSON.stringify(genders) === JSON.stringify(val);
                    return (
                      <button
                        key={lbl}
                        type="button"
                        onClick={() => setGenders([...val])}
                        className={`rounded-lg border py-2 text-xs font-medium ${
                          active ? "border-brand bg-brand/20 text-white" : "border-line bg-ink text-muted"
                        }`}
                      >
                        {lbl}
                      </button>
                    );
                  })}
                </div>
              </Field>

              <div>
                <div className="label">Intereses seleccionados por IA</div>
                <div className="flex flex-wrap gap-1.5">
                  {interests.map((item) => (
                    <span
                      key={item}
                      className="inline-flex items-center gap-1.5 rounded-full border border-brand/30 bg-brand/10 px-2.5 py-1 text-xs text-slate-100"
                    >
                      {item}
                      <button
                        type="button"
                        onClick={() => setInterests((list) => list.filter((x) => x !== item))}
                        className="text-muted hover:text-white"
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between gap-2 border-t border-line pt-4">
              <button type="button" className="btn-ghost" onClick={() => setStep(1)}>
                ← Atrás
              </button>
              <button type="button" className="btn-primary" disabled={!selectedPins.length} onClick={() => setStep(3)}>
                Siguiente: Presupuesto →
              </button>
            </div>
          </div>
        </div>
      )}

      {/* PASO 3: PRESUPUESTO */}
      {step === 3 && (
        <div className="card mx-auto max-w-3xl space-y-6">
          <div>
            <h2 className="text-lg font-semibold">¿Cuánto quieres invertir al día?</h2>
            <p className="text-xs text-muted">Puedes pausar o cambiar tu presupuesto en cualquier momento. Sin plazos forzosos.</p>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {BUDGET_PRESETS_USD.map((b) => (
              <button
                key={b.usd}
                type="button"
                onClick={() => setBudgetDailyUsd(b.usd)}
                className={`rounded-xl border p-4 text-left transition ${
                  budgetDailyUsd === b.usd
                    ? "border-brand bg-brand/15"
                    : "border-line bg-ink/50 hover:border-brand/40"
                }`}
              >
                <div className="text-lg font-bold text-white">{b.label}</div>
                <div className="mt-1 text-xs text-muted">{b.sub}</div>
              </button>
            ))}
          </div>

          <div className="rounded-xl border border-line bg-ink/60 p-4 space-y-3">
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted">Presupuesto diario exacto (USD)</span>
              <span className="text-xl font-bold text-brand">${budgetDailyUsd} USD / día</span>
            </div>
            <input
              type="range"
              min={3}
              max={150}
              step={1}
              value={budgetDailyUsd}
              onChange={(e) => setBudgetDailyUsd(Number(e.target.value))}
              className="w-full accent-brand"
            />
            <div className="grid gap-3 pt-2 sm:grid-cols-3 text-xs">
              <div className="rounded-lg border border-line bg-panel p-3">
                <div className="text-muted">Alcance diario estimado</div>
                <div className="mt-1 text-base font-semibold text-white">
                  {dailyReachLow.toLocaleString("es-MX")} – {dailyReachHigh.toLocaleString("es-MX")} personas
                </div>
              </div>
              <div className="rounded-lg border border-line bg-panel p-3">
                <div className="text-muted">Resultados est. / mes</div>
                <div className="mt-1 text-base font-semibold text-emerald-300">~{estMonthlyResults} {activeGoalObj.key === "WHATSAPP" ? "mensajes" : "resultados"}</div>
              </div>
              <div className="rounded-lg border border-line bg-panel p-3">
                <div className="text-muted">Objetivo elegido</div>
                <div className="mt-1 text-base font-semibold text-brand">{activeGoalObj.icon} {activeGoalObj.title}</div>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between border-t border-line pt-4">
            <button type="button" className="btn-ghost" onClick={() => setStep(2)}>
              ← Atrás
            </button>
            <button type="button" className="btn-primary px-6" onClick={goToCreativeStep}>
              Siguiente: Creativo y copy IA →
            </button>
          </div>
        </div>
      )}

      {/* PASO 4: CREATIVO (SUBIR PROPIO O CREAR CON IA) */}
      {step === 4 && (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="card space-y-5 lg:col-span-3">
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setCreativeMode("ai")}
                className={`rounded-xl border p-4 text-left transition ${
                  creativeMode === "ai" ? "border-brand bg-brand/15" : "border-line bg-ink/50 hover:border-brand/40"
                }`}
              >
                <div className="text-lg">✨</div>
                <div className="mt-1 font-semibold text-white">Crear con IA de Ads Quantum</div>
                <div className="text-xs text-muted">Copys ganadores + imagen con ChatGPT o Gemini</div>
              </button>
              <button
                type="button"
                onClick={() => setCreativeMode("upload")}
                className={`rounded-xl border p-4 text-left transition ${
                  creativeMode === "upload" ? "border-brand bg-brand/15" : "border-line bg-ink/50 hover:border-brand/40"
                }`}
              >
                <div className="text-lg">📤</div>
                <div className="mt-1 font-semibold text-white">Subir mi propio creativo</div>
                <div className="text-xs text-muted">Usa tu foto o diseño listo (JPG, PNG, WEBP)</div>
              </button>
            </div>

            {creativeMode === "upload" ? (
              <div className="space-y-4">
                <Field label="Sube tu imagen publicitaria" hint="Recomendado: formato vertical 4:5 o cuadrado 1:1">
                  <input
                    type="file"
                    accept="image/*"
                    className="block w-full rounded-lg border border-dashed border-brand/40 bg-ink p-4 text-sm text-muted file:mr-4 file:rounded-md file:border-0 file:bg-brand/20 file:px-3 file:py-1.5 file:text-brand"
                    onChange={(e) => e.target.files?.[0] && uploadCreative.mutate(e.target.files[0])}
                  />
                </Field>
                {uploadCreative.isPending && <Spinner label="Procesando tu imagen…" />}
                {uploadedB64 && (
                  <img src={b64src(uploadedB64)} alt="Creativo subido" className="max-h-72 rounded-xl border border-line object-contain" />
                )}
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-end gap-3">
                  <div className="flex-1">
                    <Field label="Motor de generación de imagen">
                      <select
                        className="input"
                        value={aiImageProvider}
                        onChange={(e) => setAiImageProvider(e.target.value as ImageProvider)}
                      >
                        <option value="auto">Automático (ChatGPT / Gemini)</option>
                        <option value="openai">ChatGPT (gpt-image-1)</option>
                        <option value="gemini">Gemini (Nano Banana 2.1)</option>
                      </select>
                    </Field>
                  </div>
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={generateAiCreative.isPending}
                    onClick={() => generateAiCreative.mutate()}
                  >
                    {generateAiCreative.isPending ? <Spinner label="Creando imagen IA…" /> : "🎨 Generar imagen con IA"}
                  </button>
                </div>

                {aiImages.length > 0 && (
                  <div className="grid grid-cols-2 gap-3">
                    {aiImages.map((img, i) => (
                      <button
                        key={i}
                        type="button"
                        onClick={() => setSelectedAiImageIdx(i)}
                        className={`overflow-hidden rounded-xl border-2 ${selectedAiImageIdx === i ? "border-brand" : "border-line"}`}
                      >
                        <img src={b64src(img.image_b64)} alt="Creativo IA" className="aspect-[4/5] w-full object-cover" />
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}

            <ErrorBox error={predictCampaign.error || generateAiCreative.error || uploadCreative.error} />

            {/* Copys generados predictivamente */}
            <div className="space-y-3 border-t border-line pt-4">
              <div className="flex items-center justify-between">
                <div className="label mb-0">Textos ganadores sugeridos por IA</div>
                <button
                  type="button"
                  className="text-xs text-brand hover:underline"
                  disabled={predictCampaign.isPending}
                  onClick={() => predictCampaign.mutate()}
                >
                  {predictCampaign.isPending ? "Generando…" : "↻ Regenerar textos e inteligencia"}
                </button>
              </div>

              {predictCampaign.isPending && (
                <div className="rounded-lg border border-brand/30 bg-brand/5 p-4 text-xs text-slate-200">
                  <Spinner label="Ads Quantum está analizando Meta Ads Library y redactando 3 anuncios ganadores…" />
                </div>
              )}

              {strategy?.ad_copy_variants && strategy.ad_copy_variants.length > 0 && (
                <div className="space-y-2">
                  {strategy.ad_copy_variants.map((v, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => {
                        setSelectedCopyIdx(i);
                        setHeadline(v.headline);
                        setBodyText(v.primary_text);
                      }}
                      className={`block w-full rounded-lg border p-3 text-left text-xs transition ${
                        selectedCopyIdx === i ? "border-brand bg-brand/15" : "border-line bg-ink/50 hover:border-brand/40"
                      }`}
                    >
                      <div className="mb-1 flex justify-between font-semibold text-brand">
                        <span>{v.angle}</span>
                        <span className="text-slate-300">{v.headline}</span>
                      </div>
                      <p className="whitespace-pre-line text-slate-200">{v.primary_text}</p>
                    </button>
                  ))}
                </div>
              )}

              <div className="grid gap-3 pt-1">
                <Field label="Titular del anuncio">
                  <input
                    className="input"
                    value={headline}
                    onChange={(e) => setHeadline(e.target.value)}
                    placeholder={whatToAdvertise.slice(0, 45) || "Titular de tu anuncio"}
                  />
                </Field>
                <Field label="Texto del anuncio">
                  <textarea
                    className="input min-h-24"
                    value={bodyText}
                    onChange={(e) => setBodyText(e.target.value)}
                    placeholder="Texto principal que verán tus clientes en Facebook e Instagram…"
                  />
                </Field>
              </div>
            </div>

            <div className="flex items-center justify-between border-t border-line pt-4">
              <button type="button" className="btn-ghost" onClick={() => setStep(3)}>
                ← Atrás
              </button>
              <button type="button" className="btn-primary px-6" onClick={() => setStep(5)}>
                Siguiente: Revisar y lanzar →
              </button>
            </div>
          </div>

          {/* COLUMNA DERECHA: REFERENTES GANADORES DE META ADS LIBRARY */}
          <div className="card space-y-4 lg:col-span-2">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-white">🔍 Inteligencia competitiva</h3>
              {adsLibraryUrl && (
                <a href={adsLibraryUrl} target="_blank" rel="noreferrer" className="text-xs text-brand hover:underline">
                  Meta Ads Library ↗
                </a>
              )}
            </div>
            {strategy?.compliance && (
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
                ✓ Cumplimiento COFEPRIS / Meta: <strong>{strategy.compliance.score}/100</strong>
              </div>
            )}
            {competitorAds.length === 0 ? (
              <p className="text-xs text-muted">
                Aquí aparecerán los referentes ganadores de tu sector detectados en Meta Ads Library y Qdrant en cuanto la IA termine el análisis.
              </p>
            ) : (
              <div className="space-y-2.5">
                {competitorAds.slice(0, 3).map((ad) => (
                  <div key={ad.id} className="rounded-lg border border-line bg-ink/60 p-3 text-xs space-y-1">
                    <div className="flex justify-between gap-2 font-semibold text-slate-100">
                      <span className="truncate">{ad.page_name}</span>
                      <span className="text-brand">{ad.ctr_score}/10</span>
                    </div>
                    <p className="line-clamp-3 text-muted">{ad.copy_excerpt}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* PASO 5: REVISAR Y LANZAR EN PAUSA */}
      {step === 5 && (
        <div className="grid gap-6 lg:grid-cols-5">
          <div className="card space-y-5 lg:col-span-3">
            <h2 className="text-lg font-semibold">Resumen final listo para Meta Ads</h2>

            <div className="grid gap-3 rounded-xl border border-line bg-ink/60 p-4 text-xs sm:grid-cols-2">
              <div>
                <div className="text-muted">Objetivo</div>
                <div className="font-semibold text-white">{activeGoalObj.icon} {activeGoalObj.title}</div>
              </div>
              <div>
                <div className="text-muted">Presupuesto diario</div>
                <div className="font-semibold text-brand">${budgetDailyUsd} USD / día</div>
              </div>
              <div>
                <div className="text-muted">Cobertura geográfica ({geoScope})</div>
                <div className="font-semibold text-white">{geoSummaryText}</div>
              </div>
              <div>
                <div className="text-muted">Audiencia predictiva</div>
                <div className="font-semibold text-white">
                  {ageMin}–{ageMax} años · {genders.length === 2 ? "Todos" : genders[0] === 2 ? "Mujeres" : "Hombres"}
                </div>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="ID de Página de Facebook" hint="Requerido para publicar en Facebook e Instagram">
                <input
                  className="input"
                  required
                  value={pageId}
                  onChange={(e) => setPageId(e.target.value)}
                  placeholder="581025721767019"
                />
              </Field>
              {goal === "WHATSAPP" || goal === "ENGAGEMENT" ? (
                <Field label="WhatsApp donde llegarán mensajes" hint="Incluye código de país (ej. 5216692131648)">
                  <input
                    className="input"
                    value={whatsappNumber}
                    onChange={(e) => setWhatsappNumber(e.target.value)}
                    placeholder="5216692131648"
                  />
                </Field>
              ) : (
                <Field label="Enlace de destino (Web / Landing)">
                  <input
                    className="input"
                    type="url"
                    value={destinationUrl}
                    onChange={(e) => setDestinationUrl(e.target.value)}
                    placeholder="https://tusitio.com"
                  />
                </Field>
              )}
            </div>

            <div className="rounded-lg border border-brand/30 bg-brand/10 px-4 py-3 text-xs text-slate-200">
              🛡️ <strong>Protección de presupuesto:</strong> Todas las campañas se crean en estado <strong>PAUSA</strong> en Meta Ads para que puedas revisarlas antes de activar el gasto.
            </div>

            <ErrorBox error={launchCampaign.error} />
            {launchCampaign.isSuccess && (
              <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
                ¡Campaña creada en Meta Ads (ID {launchCampaign.data.campaign_id}) en estado PAUSA!{" "}
                <Link to="/dashboard" className="font-semibold underline">
                  Ver en Dashboard →
                </Link>
              </div>
            )}

            <div className="flex items-center justify-between border-t border-line pt-4">
              <button type="button" className="btn-ghost" onClick={() => setStep(4)}>
                ← Atrás
              </button>
              <button
                type="button"
                className="btn-primary px-6"
                disabled={launchCampaign.isPending || !pageId.trim()}
                onClick={() => launchCampaign.mutate()}
              >
                {launchCampaign.isPending ? <Spinner label="Creando campaña en Meta…" /> : "🚀 Crear campaña en Meta (PAUSA)"}
              </button>
            </div>
          </div>

          {/* VISTA PREVIA DEL ANUNCIO */}
          <div className="card space-y-3 lg:col-span-2">
            <div className="label">Vista previa del anuncio</div>
            <div className="overflow-hidden rounded-xl border border-line bg-ink">
              {activeImageB64 ? (
                <img src={b64src(activeImageB64)} alt="Vista previa" className="aspect-[4/5] w-full object-cover" />
              ) : (
                <div className="grid aspect-square place-items-center p-6 text-center text-xs text-muted">
                  Sin imagen aún (puedes volver al paso 4 para subir tu diseño o generarlo con IA).
                </div>
              )}
              <div className="p-4 space-y-2">
                <p className="whitespace-pre-line text-xs text-slate-200">
                  {bodyText || `Descubre ${whatToAdvertise || "tu producto o servicio"}.`}
                </p>
                <div className="flex items-center justify-between border-t border-line pt-3">
                  <div className="text-sm font-semibold text-white">{headline || whatToAdvertise.slice(0, 42) || "Tu anuncio"}</div>
                  <span className="rounded-md bg-brand/20 px-2.5 py-1 text-xs font-semibold text-brand">
                    {goal === "WHATSAPP" ? "WhatsApp" : "Más info"}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
