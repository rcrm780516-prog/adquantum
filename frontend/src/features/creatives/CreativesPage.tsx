import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useDraft } from "../../store/draft";
import type { ImageProvider } from "../../types/api";
import { b64src, ErrorBox, Field, PageHeader, Spinner } from "../../components/ui";

const DEFAULT_PROMPT =
  "High quality commercial Meta Ads photography 4:5 vertical, clean modern studio lighting, trustworthy brand atmosphere, 8k, no text, no watermark";

export default function CreativesPage() {
  const { strategy, referenceB64, setReference, images, setImages, selectedImage, selectImage } = useDraft();
  const nav = useNavigate();
  const [prompts, setPrompts] = useState<string[]>(strategy?.image_prompts?.length ? strategy.image_prompts : [DEFAULT_PROMPT]);
  const [provider, setProvider] = useState<ImageProvider>("auto");
  const [aspectRatio, setAspectRatio] = useState("4:5");
  const [failed, setFailed] = useState<string[]>([]);

  const upload = useMutation({
    mutationFn: (f: File) => api.uploadReference(f),
    onSuccess: (r) => setReference(r.image_b64),
  });

  const gen = useMutation({
    mutationFn: () =>
      api.generateCreatives({
        image_prompts: prompts.filter(Boolean),
        reference_image_b64: referenceB64 ?? undefined,
        aspect_ratios: prompts.filter(Boolean).map(() => aspectRatio),
        provider,
      }),
    onSuccess: (r) => {
      setImages(
        r.creatives.flatMap((c) =>
          c.status === "success" ? [{ prompt: c.prompt, image_b64: c.image_b64, aspect_ratio: c.aspect_ratio }] : [],
        ),
      );
      setFailed(r.creatives.flatMap((c) => (c.status === "error" ? [c.error] : [])));
    },
  });

  return (
    <>
      <PageHeader
        title="Creativos IA"
        subtitle="Genera imágenes publicitarias con ChatGPT (gpt-image-1) o Gemini (Nano Banana 2.1) listas para Meta Feed y Reels."
      />
      <div className="grid gap-6 lg:grid-cols-5">
        <div className="card space-y-4 lg:col-span-2">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Motor de imagen IA">
              <select className="input" value={provider} onChange={(e) => setProvider(e.target.value as ImageProvider)}>
                <option value="auto">Automático (ChatGPT / Gemini)</option>
                <option value="openai">ChatGPT (gpt-image-1)</option>
                <option value="gemini">Gemini (Nano Banana 2.1)</option>
              </select>
            </Field>
            <Field label="Formato Meta Ads">
              <select className="input" value={aspectRatio} onChange={(e) => setAspectRatio(e.target.value)}>
                <option value="4:5">4:5 · Feed Vertical (Recomendado)</option>
                <option value="1:1">1:1 · Cuadrado Feed</option>
                <option value="9:16">9:16 · Reels y Stories</option>
              </select>
            </Field>
          </div>

          {prompts.map((p, i) => (
            <Field key={i} label={`Prompt visual ${i + 1}`}>
              <textarea
                className="input min-h-20"
                value={p}
                onChange={(e) => setPrompts((ps) => ps.map((x, j) => (j === i ? e.target.value : x)))}
              />
            </Field>
          ))}

          <Field label="Foto de referencia (opcional)" hint="Tu foto, logo o producto para integrarlo en el anuncio">
            <input
              type="file"
              accept="image/*"
              className="block w-full text-sm text-muted file:mr-3 file:rounded-md file:border-0 file:bg-white/10 file:px-3 file:py-1.5 file:text-slate-100"
              onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])}
            />
          </Field>
          {upload.isPending && <Spinner label="Subiendo referencia…" />}
          {referenceB64 && (
            <div className="flex items-center gap-3">
              <img src={b64src(referenceB64)} alt="Referencia" className="h-16 w-16 rounded-lg object-cover" />
              <button type="button" className="text-xs text-muted hover:text-white" onClick={() => setReference(null)}>
                Quitar referencia
              </button>
            </div>
          )}

          <ErrorBox error={upload.error || gen.error} />
          <button className="btn-primary w-full" disabled={gen.isPending || !prompts.some(Boolean)} onClick={() => gen.mutate()}>
            {gen.isPending ? <Spinner label="Generando creativos con IA…" /> : images.length ? "Volver a generar" : "🎨 Generar creativos IA"}
          </button>
        </div>

        <div className="space-y-4 lg:col-span-3">
          {failed.length > 0 && <ErrorBox error={failed[0]} />}
          {images.length === 0 ? (
            <div className="card grid min-h-64 place-items-center text-center text-sm text-muted">
              Las imágenes publicitarias aparecerán aquí. También puedes subir tu propia foto y usarla directamente en Lanzar Meta.
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-4">
                {images.map((img, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => selectImage(i)}
                    className={`overflow-hidden rounded-xl border-2 ${selectedImage === i ? "border-brand" : "border-transparent hover:border-line"}`}
                  >
                    <img src={b64src(img.image_b64)} alt={img.prompt} className="aspect-[4/5] w-full object-cover" />
                  </button>
                ))}
              </div>
              <button className="btn-primary" disabled={selectedImage == null} onClick={() => nav("/launch")}>
                Continuar a Lanzar en Meta →
              </button>
            </>
          )}
        </div>
      </div>
    </>
  );
}
