import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, queryKeys } from "../../lib/api";
import { useSession } from "../../store/session";
import { ErrorBox, Field, PageHeader, Spinner } from "../../components/ui";

const NICHES = [
  ["medico", "Médico / especialista"],
  ["dermatologia", "Dermatología"],
  ["estetica", "Medicina estética"],
  ["dental", "Dental"],
  ["spa", "Spa y bienestar"],
  ["restaurante", "Restaurante"],
  ["turismo", "Turismo"],
  ["real_estate", "Inmobiliaria"],
  ["general", "Otro"],
];

export default function OnboardingPage() {
  const me = useSession((s) => s.me);
  const qc = useQueryClient();
  const nav = useNavigate();
  const [form, setForm] = useState({
    niche: me?.niche ?? "",
    business_name: me?.business_name ?? "",
    city: me?.city ?? "",
    country: "MX",
    meta_ad_account_id: "",
    google_ads_customer_id: "",
  });
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const save = useMutation({
    mutationFn: () =>
      api.onboarding({
        ...form,
        meta_ad_account_id: form.meta_ad_account_id || undefined,
        google_ads_customer_id: form.google_ads_customer_id || undefined,
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: queryKeys.me });
      nav("/dashboard");
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate();
  };

  return (
    <>
      <PageHeader title="Perfil y cuentas publicitarias" subtitle="Esto personaliza la estrategia y conecta tus cuentas de anuncios." />
      <form onSubmit={submit} className="card grid max-w-2xl gap-5 md:grid-cols-2">
        <Field label="Giro del negocio">
          <select className="input" value={form.niche} onChange={set("niche")} required>
            <option value="" disabled>Selecciona…</option>
            {NICHES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </Field>
        <Field label="Nombre del negocio">
          <input className="input" value={form.business_name} onChange={set("business_name")} required placeholder="Clínica Ejemplo" />
        </Field>
        <Field label="Ciudad">
          <input className="input" value={form.city} onChange={set("city")} required placeholder="Cancún" />
        </Field>
        <Field label="País">
          <input className="input" value={form.country} onChange={set("country")} maxLength={2} />
        </Field>
        <Field label="ID cuenta Meta Ads" hint="Con o sin el prefijo act_">
          <input className="input" value={form.meta_ad_account_id} onChange={set("meta_ad_account_id")} placeholder="act_1234567890" />
        </Field>
        <Field label="ID cliente Google Ads" hint="Formato 123-456-7890">
          <input className="input" value={form.google_ads_customer_id} onChange={set("google_ads_customer_id")} placeholder="123-456-7890" />
        </Field>
        <div className="md:col-span-2 space-y-3">
          <ErrorBox error={save.error} />
          <button className="btn-primary" disabled={save.isPending}>
            {save.isPending ? <Spinner label="Guardando…" /> : "Guardar y continuar"}
          </button>
          <p className="text-xs text-muted">Virtuoso verifica el acceso a cada cuenta antes de lanzar campañas reales.</p>
        </div>
      </form>
    </>
  );
}
