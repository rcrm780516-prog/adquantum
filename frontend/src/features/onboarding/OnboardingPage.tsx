import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, queryKeys } from "../../lib/api";
import { useSession } from "../../store/session";
import { ErrorBox, Field, PageHeader, Spinner } from "../../components/ui";

const NICHES = [
  ["traumatología", "Traumatología y Ortopedia"],
  ["dermatología", "Dermatología / Medicina estética"],
  ["odontología", "Odontología / Clínica dental"],
  ["pediatría", "Pediatría"],
  ["otorrinolaringología", "Otorrinolaringología"],
  ["urología", "Urología"],
  ["medicina_general", "Medicina general / Clínica"],
  ["spa", "Spa y bienestar"],
  ["real_estate", "Inmobiliaria / Bienes raíces"],
  ["ecommerce", "Tienda online / Ecommerce"],
  ["general", "Otro negocio local"],
];

export default function OnboardingPage() {
  const me = useSession((s) => s.me);
  const qc = useQueryClient();
  const nav = useNavigate();

  const existingMetaAcc = me?.ad_accounts?.find((a) => a.platform === "META")?.account_id ?? "";
  const [form, setForm] = useState({
    niche: me?.niche ?? "",
    business_name: me?.business_name ?? "",
    city: me?.city ?? "",
    country: me?.country ?? "MX",
    whatsapp_number: me?.whatsapp_number ?? "",
    meta_page_id: me?.meta_page_id ?? "",
    meta_ad_account_id: existingMetaAcc,
  });
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const save = useMutation({
    mutationFn: () =>
      api.onboarding({
        ...form,
        whatsapp_number: form.whatsapp_number || undefined,
        meta_page_id: form.meta_page_id || undefined,
        meta_ad_account_id: form.meta_ad_account_id || undefined,
        auto_verify_meta: Boolean(form.meta_ad_account_id),
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: queryKeys.me });
      nav("/brief");
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate();
  };

  return (
    <>
      <PageHeader
        title="Perfil del negocio y cuenta Meta Ads"
        subtitle="Conecta tu información una sola vez para personalizar tu segmentación automática, Click-to-WhatsApp y publicaciones orgánicas."
      />
      <form onSubmit={submit} className="card grid max-w-2xl gap-5 md:grid-cols-2">
        <Field label="Giro / Especialidad">
          <select className="input" value={form.niche} onChange={set("niche")} required>
            <option value="" disabled>
              Selecciona…
            </option>
            {NICHES.map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Nombre del negocio o especialista">
          <input className="input" value={form.business_name} onChange={set("business_name")} required placeholder="Dra. Karla Verdugo" />
        </Field>
        <Field label="Ciudad principal">
          <input className="input" value={form.city} onChange={set("city")} required placeholder="Mazatlán" />
        </Field>
        <Field label="País">
          <input className="input" value={form.country} onChange={set("country")} maxLength={2} />
        </Field>
        <Field label="WhatsApp para citas" hint="Incluye código de país (ej. 5216692131648)">
          <input className="input" value={form.whatsapp_number} onChange={set("whatsapp_number")} placeholder="5216692131648" />
        </Field>
        <Field label="ID de Página de Facebook" hint="Usado en tus anuncios y publicaciones IA">
          <input className="input" value={form.meta_page_id} onChange={set("meta_page_id")} placeholder="581025721767019" />
        </Field>
        <div className="md:col-span-2">
          <Field label="ID cuenta publicitaria Meta Ads" hint="Con o sin el prefijo act_ (Virtuoso verifica el acceso automáticamente)">
            <input className="input" value={form.meta_ad_account_id} onChange={set("meta_ad_account_id")} placeholder="act_3198067140394941" />
          </Field>
        </div>
        <div className="md:col-span-2 space-y-3">
          <ErrorBox error={save.error} />
          <button className="btn-primary" disabled={save.isPending}>
            {save.isPending ? <Spinner label="Guardando perfil…" /> : "Guardar y crear mi estrategia IA →"}
          </button>
        </div>
      </form>
    </>
  );
}
