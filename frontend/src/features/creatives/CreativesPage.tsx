import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useDraft } from "../../store/draft";
import { b64src, ErrorBox, Field, PageHeader, Spinner } from "../../components/ui";

export default function CreativesPage() {
  const { strategy, referenceB64, setReference, images, setImages, selectedImage, selectImage } = useDraft();
  const nav = useNavigate();
  const [prompts, setPrompts] = useState<string[]>(strategy?.image_prompts ?? []);
  const [failed, setFailed] = useState<string[]>([]);

  const upload = useMutation({
    mutationFn: (f: File) => api.uploadReference(f),
    onSuccess: (r) => setReference(r.image_b64),
  });

  const gen = useMutation({
    mutationFn: () => api.generateCreatives({ image_prompts: prompts.filter(Boolean), reference_image_b64: referenceB64 ?? undefined }),
    onSuccess: (r) => {
      setImages(r.creatives.flatMap((c) => (c.status === "success" ? [{ prompt: c.prompt, image_b64: c.image_b64 }] : [])));
      setFailed(r.creatives.flatMap((c) => (c.status === "error" ? [c.error] : [])));
    },
  });

  if (!strategy)
    return (
      <>
        <PageHeader title="Creativos" />
        <div className="card text-sm text-muted">
          Primero genera una estrategia en el <Link to="/brief" className="text-brand hover:underline">brief</Link>.
        </div>
      </>
    );

  return (
    <>
      <PageHeader title="Creativos" subtitle="Ajusta los prompts, sube una referencia opcional y genera las imágenes." />
      <div className="grid gap-6 lg:grid-cols-5">
        <div className="card space-y-4 lg:col-span-2">
          {prompts.map((p, i) => (
            <Field key={i} label={`Prompt ${i + 1}`}>
              <textarea className="input min-h-20" value={p} onChange={(e) => setPrompts((ps) => ps.map((x, j) => (j === i ? e.target.value : x)))} />
            </Field>
          ))}
          <Field label="Imagen de referencia (opcional)" hint="Logo, foto del doctor o del producto">
            <input
              type="file"
              accept="image/*"
              className="block w-full text-sm text-muted file:mr-3 file:rounded-md file:border-0 file:bg-white/10 file:px-3 file:py-1.5 file:text-slate-100"
              onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])}
            />
          </Field>
          {upload.isPending && <Spinner label="Subiendo…" />}
          {referenceB64 && (
            <div className="flex items-center gap-3">
              <img src={b64src(referenceB64)} alt="Referencia" className="h-16 w-16 rounded-lg object-cover" />
              <button className="text-xs text-muted hover:text-white" onClick={() => setReference(null)}>Quitar</button>
            </div>
          )}
          <ErrorBox error={upload.error || gen.error} />
          <button className="btn-primary w-full" disabled={gen.isPending || !prompts.some(Boolean)} onClick={() => gen.mutate()}>
            {gen.isPending ? <Spinner label="Generando imágenes (≈1 min)…" /> : images.length ? "Volver a generar" : "Generar imágenes"}
          </button>
        </div>

        <div className="space-y-4 lg:col-span-3">
          {failed.length > 0 && <ErrorBox error={`${failed.length} imagen(es) fallaron: ${failed[0]}`} />}
          {images.length === 0 ? (
            <div className="card grid min-h-64 place-items-center text-sm text-muted">Las imágenes aparecerán aquí.</div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-4">
                {images.map((img, i) => (
                  <button
                    key={i}
                    onClick={() => selectImage(i)}
                    className={`overflow-hidden rounded-xl border-2 ${selectedImage === i ? "border-brand" : "border-transparent hover:border-line"}`}
                  >
                    <img src={b64src(img.image_b64)} alt={img.prompt} className="aspect-square w-full object-cover" />
                  </button>
                ))}
              </div>
              <button className="btn-primary" disabled={selectedImage == null} onClick={() => nav("/launch")}>Continuar a lanzar →</button>
            </>
          )}
        </div>
      </div>
    </>
  );
}
