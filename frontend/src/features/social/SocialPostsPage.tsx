import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, queryKeys } from "../../lib/api";
import { useSession } from "../../store/session";
import type { SocialPost } from "../../types/api";
import { b64src, ErrorBox, Field, PageHeader, Spinner } from "../../components/ui";

const STATUS_STYLE: Record<SocialPost["status"], string> = {
  DRAFT: "bg-white/10 text-slate-200 border-line",
  SCHEDULED: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  PUBLISHED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  FAILED: "bg-red-500/15 text-red-300 border-red-500/30",
};

const STATUS_LABEL: Record<SocialPost["status"], string> = {
  DRAFT: "Borrador",
  SCHEDULED: "Programada",
  PUBLISHED: "Publicada",
  FAILED: "Error al publicar",
};

export default function SocialPostsPage() {
  const me = useSession((s) => s.me);
  const qc = useQueryClient();

  const [topic, setTopic] = useState("");
  const [count, setCount] = useState(3);
  const [tone, setTone] = useState("profesional, cercano y persuasivo");
  const [pageId, setPageId] = useState(me?.meta_page_id ?? "");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [scheduleByPost, setScheduleByPost] = useState<Record<string, string>>({});
  const [activePostId, setActivePostId] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);

  const listQuery = useQuery({ queryKey: queryKeys.socialPosts, queryFn: api.listSocialPosts });
  const posts = listQuery.data?.posts ?? [];

  const generate = useMutation({
    mutationFn: () =>
      api.generateSocialPosts({
        topic: topic.trim(),
        count,
        tone,
        city: me?.city ?? undefined,
        save_as_drafts: true,
      }),
    onSuccess: async () => {
      setActionError(null);
      setActionMessage("¡Publicaciones generadas con IA y guardadas como borradores!");
      await qc.invalidateQueries({ queryKey: queryKeys.socialPosts });
    },
    onError: (err) => setActionError(err),
  });

  const generateImageForPost = useMutation({
    mutationFn: async (post: SocialPost) => {
      setActivePostId(post.id);
      const res = await api.generateCreatives({
        image_prompts: [post.image_prompt || `Editorial 4:5 vertical photo about ${post.topic}, clean lighting, 8k, no text`],
        aspect_ratios: ["4:5"],
        provider: "auto",
      });
      const first = res.creatives.find((c) => c.status === "success");
      if (!first || first.status !== "success") {
        const err = res.creatives.find((c) => c.status === "error");
        throw new Error(err && err.status === "error" ? err.error : "No se pudo generar la imagen.");
      }
      return api.saveSocialPost({
        id: post.id,
        topic: post.topic,
        platform: post.platform,
        page_id: pageId || post.page_id || undefined,
        content_pillar: post.content_pillar ?? undefined,
        hook: post.hook ?? undefined,
        caption: post.caption,
        hashtags: post.hashtags,
        cta: post.cta ?? undefined,
        image_prompt: post.image_prompt ?? undefined,
        image_b64: first.image_b64,
        suggested_schedule: post.suggested_schedule ?? undefined,
      });
    },
    onSuccess: async () => {
      setActivePostId(null);
      setActionError(null);
      setActionMessage("Imagen IA generada y adjuntada a la publicación.");
      await qc.invalidateQueries({ queryKey: queryKeys.socialPosts });
    },
    onError: (err) => {
      setActivePostId(null);
      setActionError(err);
    },
  });

  const publish = useMutation({
    mutationFn: async (post: SocialPost) => {
      setActivePostId(post.id);
      const schedLocal = scheduleByPost[post.id];
      const scheduledIso = schedLocal ? new Date(schedLocal).toISOString() : undefined;
      return api.publishSocialPost(post.id, {
        page_id: pageId.trim() || post.page_id || undefined,
        scheduled_for: scheduledIso,
        include_hashtags: true,
      });
    },
    onSuccess: async (updated) => {
      setActivePostId(null);
      setActionError(null);
      setActionMessage(
        updated.status === "SCHEDULED"
          ? `Publicación programada en Facebook (ID ${updated.meta_post_id ?? "ok"}).`
          : `¡Publicación enviada en vivo a Facebook (ID ${updated.meta_post_id ?? "ok"})!`,
      );
      await qc.invalidateQueries({ queryKey: queryKeys.socialPosts });
    },
    onError: (err) => {
      setActivePostId(null);
      setActionError(err);
    },
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.deleteSocialPost(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.socialPosts }),
  });

  const onGenerate = (e: FormEvent) => {
    e.preventDefault();
    if (topic.trim().length < 4) return;
    generate.mutate();
  };

  const copyPost = async (p: SocialPost) => {
    const full = [p.hook, p.caption, p.cta ? `👉 ${p.cta}` : "", p.hashtags.join(" ")].filter(Boolean).join("\n\n");
    await navigator.clipboard.writeText(full);
    setCopiedId(p.id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  return (
    <>
      <PageHeader
        title="Publicaciones Automatizadas con IA"
        subtitle="Genera contenido orgánico listo para Facebook e Instagram (copy, hashtags, horarios e imagen IA) y publícalo o prográmalo desde aquí."
      />

      <form onSubmit={onGenerate} className="card mb-6 grid gap-4 md:grid-cols-12">
        <div className="md:col-span-6">
          <Field label="¿Sobre qué tema quieres publicar esta semana?">
            <input
              className="input"
              required
              minLength={4}
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="Ej: Cómo prevenir lesiones de rodilla al correr, beneficios de consulta oportuna…"
            />
          </Field>
        </div>
        <div className="md:col-span-2">
          <Field label="Cantidad">
            <select className="input" value={count} onChange={(e) => setCount(Number(e.target.value))}>
              <option value={1}>1 post</option>
              <option value={3}>3 posts (Semana)</option>
              <option value={5}>5 posts (Pack Pro)</option>
            </select>
          </Field>
        </div>
        <div className="md:col-span-4">
          <Field label="Tono de marca">
            <select className="input" value={tone} onChange={(e) => setTone(e.target.value)}>
              <option value="profesional, cercano y persuasivo">Profesional y cercano</option>
              <option value="educativo, claro y empático">Educativo / Autoridad</option>
              <option value="dinámico, directo y enfocado a citas">Directo a citas / WhatsApp</option>
            </select>
          </Field>
        </div>

        <div className="md:col-span-5">
          <Field label="ID de Página de Facebook (para publicar/programar)" hint="Puedes guardarlo fijo en Perfil y cuentas">
            <input
              className="input"
              value={pageId}
              onChange={(e) => setPageId(e.target.value)}
              placeholder="581025721767019"
            />
          </Field>
        </div>

        <div className="flex items-end md:col-span-7">
          <button className="btn-primary w-full md:w-auto" disabled={generate.isPending || topic.trim().length < 4}>
            {generate.isPending ? <Spinner label="Creando publicaciones con IA…" /> : "✨ Generar publicaciones automáticas con IA"}
          </button>
        </div>
      </form>

      {actionMessage && (
        <div className="mb-4 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
          {actionMessage}
        </div>
      )}
      <div className="mb-4">
        <ErrorBox error={actionError || listQuery.error} />
      </div>

      {listQuery.isLoading ? (
        <div className="card p-6 text-sm text-muted">
          <Spinner label="Cargando calendario de publicaciones…" />
        </div>
      ) : posts.length === 0 ? (
        <div className="card p-10 text-center text-sm text-muted">
          Aún no tienes publicaciones generadas. Escribe arriba un tema de tu negocio y AdQuantum redactará tus posts listos para publicar.
        </div>
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {posts.map((p) => {
            const busyThis = activePostId === p.id && (publish.isPending || generateImageForPost.isPending);
            return (
              <article key={p.id} className="card flex flex-col gap-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-brand/15 px-2 py-0.5 text-[11px] font-semibold text-brand">{p.platform}</span>
                    {p.content_pillar && <span className="text-xs text-muted">{p.content_pillar}</span>}
                  </div>
                  <div className="flex items-center gap-2">
                    {p.compliance_score != null && (
                      <span className="text-[11px] text-emerald-300">COFEPRIS {p.compliance_score}/100</span>
                    )}
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${STATUS_STYLE[p.status]}`}>
                      {STATUS_LABEL[p.status]}
                    </span>
                  </div>
                </div>

                {p.image_b64 && (
                  <img src={b64src(p.image_b64)} alt={p.topic} className="max-h-64 w-full rounded-lg object-cover" />
                )}

                {p.hook && <div className="text-sm font-semibold text-white">{p.hook}</div>}
                <p className="whitespace-pre-line text-sm text-slate-300">{p.caption}</p>
                {p.cta && <div className="text-xs font-medium text-brand">👉 {p.cta}</div>}
                {p.hashtags.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 text-xs text-sky-400">
                    {p.hashtags.map((t, idx) => (
                      <span key={idx}>{t}</span>
                    ))}
                  </div>
                )}

                {p.suggested_schedule && (
                  <div className="text-xs text-muted">🕒 Horario sugerido por IA: {p.suggested_schedule}</div>
                )}

                {p.error_message && (
                  <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-2.5 text-xs text-red-300">{p.error_message}</div>
                )}

                <div className="mt-auto space-y-2 border-t border-line pt-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      type="datetime-local"
                      className="input flex-1 text-xs"
                      value={scheduleByPost[p.id] ?? ""}
                      onChange={(e) => setScheduleByPost((s) => ({ ...s, [p.id]: e.target.value }))}
                      title="Opcional: fecha para programar publicación (+10 min en el futuro)"
                    />
                    <button
                      type="button"
                      className="btn-primary text-xs"
                      disabled={busyThis || p.status === "PUBLISHED"}
                      onClick={() => publish.mutate(p)}
                    >
                      {busyThis && publish.isPending ? (
                        <Spinner label="Enviando…" />
                      ) : scheduleByPost[p.id] ? (
                        "📅 Programar en FB"
                      ) : (
                        "🚀 Publicar en FB"
                      )}
                    </button>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="flex gap-2">
                      <button
                        type="button"
                        className="btn-ghost px-2.5 py-1 text-xs"
                        disabled={busyThis}
                        onClick={() => generateImageForPost.mutate(p)}
                      >
                        {busyThis && generateImageForPost.isPending ? "Generando…" : "🎨 Generar imagen IA"}
                      </button>
                      <button type="button" className="btn-ghost px-2.5 py-1 text-xs" onClick={() => copyPost(p)}>
                        {copiedId === p.id ? "✓ Copiado" : "📋 Copiar"}
                      </button>
                    </div>
                    <button
                      type="button"
                      className="text-xs text-muted hover:text-red-400"
                      onClick={() => remove.mutate(p.id)}
                    >
                      Eliminar
                    </button>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </>
  );
}
