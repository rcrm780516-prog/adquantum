import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api, queryKeys } from "../../lib/api";
import { PageHeader, Stat } from "../../components/ui";
import { COMMITS, ENDPOINTS, ENV, FLOW, MODULES, REQUIREMENTS, SNAPSHOT, STACK, type Status } from "./infraActual";

const STATUS: Record<Status, { cls: string; label: string }> = {
  ok: { cls: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30", label: "OK" },
  warn: { cls: "bg-amber-500/15 text-amber-300 border-amber-500/30", label: "Atención" },
  missing: { cls: "bg-red-500/15 text-red-300 border-red-500/30", label: "Falta" },
};

const METHOD: Record<string, string> = {
  GET: "bg-brand-2/15 text-brand-2",
  POST: "bg-brand/20 text-violet-300",
  PATCH: "bg-amber-500/20 text-amber-300",
  DELETE: "bg-red-500/20 text-red-300",
};

const TABS = ["Resumen", "Módulos", "Endpoints", "Variables", "Dependencias"] as const;
type Tab = (typeof TABS)[number];

function Pill({ status }: { status: Status }) {
  const s = STATUS[status];
  return <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${s.cls}`}>{s.label}</span>;
}

function Architecture({ vectorBackend }: { vectorBackend?: string }) {
  const box = "rounded-lg border border-line bg-ink/60 px-3 py-2 text-center text-xs";
  return (
    <div className="card">
      <div className="label">Arquitectura en producción</div>
      <div className="grid gap-3 md:grid-cols-[1fr_auto_1.5fr_auto_1fr] md:items-center">
        <div className="flex flex-col gap-2">
          <div className={`${box} border-emerald-500/40`}>
            Frontend React 18
            <br />
            <span className="text-[10px] text-emerald-300">Vite · Tailwind 4 · Railway</span>
          </div>
          <div className={box}>
            Cliente · Google OAuth
            <br />
            <span className="text-[10px] text-muted">CSRF + JWT · scrypt</span>
          </div>
        </div>
        <div className="hidden text-muted md:block">→</div>
        <div className="rounded-xl border border-brand/40 bg-brand/10 p-3">
          <div className="mb-2 text-center text-sm font-semibold">
            {SNAPSHOT.title} v{SNAPSHOT.version}
            <div className="text-[10px] font-normal text-muted">FastAPI · Railway (Railpack) · Python 3.11 · 100% Meta Ads</div>
          </div>
          <div className="grid grid-cols-3 gap-1.5">
            {MODULES.slice(0, 9).map((m) => (
              <div key={m.file} className="rounded-md bg-panel px-2 py-1.5 text-center text-[11px]">
                {m.name}
              </div>
            ))}
          </div>
        </div>
        <div className="hidden text-muted md:block">→</div>
        <div className="flex flex-col gap-2">
          <div className={box}>
            Gemini 4 · ChatGPT
            <br />
            <span className="text-[10px] text-muted">gemini-4-hydrogen · gpt-image-1</span>
          </div>
          <div className={box}>
            Meta Graph API v21
            <br />
            <span className="text-[10px] text-muted">Ads · WhatsApp · Pages · Library</span>
          </div>
          <div className={`${box} border-emerald-500/40`}>
            PostgreSQL · Qdrant
            <br />
            <span className="text-[10px] text-emerald-300">
              {vectorBackend === "qdrant_remote" ? "Railway privado · conectado" : "Railway gestionado"}
            </span>
          </div>
        </div>
      </div>
      <p className="mt-3 text-[11px] text-muted">
        Todas las campañas Meta se lanzan en estado PAUSA por seguridad. Google Ads se mantiene fuera como servicio gestionado por Virtuoso.
      </p>
    </div>
  );
}

function Flow() {
  return (
    <div className="card">
      <div className="label">Flujo autónomo v3.4</div>
      <div className="flex flex-wrap items-center gap-2">
        {FLOW.map((f, i) => (
          <div key={f} className="flex items-center gap-2">
            <span className="rounded-full border border-line bg-ink px-3 py-1 text-xs">{f}</span>
            {i < FLOW.length - 1 && <span className="text-muted">→</span>}
          </div>
        ))}
      </div>
    </div>
  );
}

function Timeline() {
  return (
    <div className="card">
      <div className="label">Evolución · mayo → dic 2026</div>
      <ol className="relative ml-2 border-l border-line">
        {COMMITS.map((c) => (
          <li key={c.hash} className="mb-3 ml-4">
            <span
              className={`absolute -left-[5px] mt-1.5 h-2.5 w-2.5 rounded-full ${
                c.kind === "producto" ? "bg-emerald-400" : c.kind === "infra" ? "bg-brand" : "bg-slate-500"
              }`}
            />
            <div className="text-xs text-muted">
              {c.date} · <code>{c.hash}</code>
            </div>
            <div className="text-sm">{c.title}</div>
          </li>
        ))}
      </ol>
    </div>
  );
}

function StackTable() {
  return (
    <div className="card overflow-x-auto">
      <div className="label">Stack actual</div>
      <table className="w-full text-sm">
        <tbody>
          {STACK.map((s) => (
            <tr key={s.layer} className="border-t border-line first:border-0">
              <td className="py-2 pr-3 text-muted">{s.layer}</td>
              <td className="py-2 pr-3 font-medium">{s.tech}</td>
              <td className="py-2 pr-3 text-xs text-slate-400">{s.detail}</td>
              <td className="py-2 text-right">
                <Pill status={s.status} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function InfraPage() {
  const [tab, setTab] = useState<Tab>("Resumen");
  const envCount = ENV.reduce((n, g) => n + g.vars.length, 0);
  const live = useQuery({ queryKey: queryKeys.healthDetails, queryFn: api.healthDetails, retry: 1 });

  const liveVersion = live.data?.version ?? SNAPSHOT.version;
  const vectorBackend = live.data?.vector_db?.backend;

  return (
    <div>
      <PageHeader
        title="Infraestructura · AdQuantum v3.4"
        subtitle={`${SNAPSHOT.environment} · ${SNAPSHOT.repo}@${SNAPSHOT.commit} · actualizado ${SNAPSHOT.updated}`}
        action={
          <span
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium ${
              live.isSuccess
                ? "border-emerald-500/30 bg-emerald-500/15 text-emerald-300"
                : "border-line bg-white/5 text-muted"
            }`}
          >
            <span className={`h-2 w-2 rounded-full ${live.isSuccess ? "bg-emerald-400" : "bg-slate-500"}`} />
            {live.isSuccess
              ? `En vivo · v${liveVersion} · ${vectorBackend === "qdrant_remote" ? "Qdrant Online" : "Vector DB"}`
              : "Verificando estado…"}
          </span>
        }
      />

      <div className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Versión activa" value={`v${liveVersion}`} />
        <Stat label="Módulos" value={MODULES.length} />
        <Stat label="Endpoints" value={ENDPOINTS.length} />
        <Stat label="Variables" value={envCount} />
      </div>

      <div className="mb-4 flex gap-1 overflow-x-auto border-b border-line">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`whitespace-nowrap border-b-2 px-3 py-2 text-sm ${tab === t ? "border-brand text-white" : "border-transparent text-muted hover:text-slate-200"}`}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "Resumen" && (
        <div className="grid gap-4">
          <Architecture vectorBackend={vectorBackend} />
          <Flow />
          <div className="grid gap-4 lg:grid-cols-[1.6fr_1fr]">
            <StackTable />
            <Timeline />
          </div>
        </div>
      )}

      {tab === "Módulos" && (
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {MODULES.map((m) => (
            <div key={m.file} className="card">
              <div className="flex items-center justify-between gap-2">
                <div className="font-semibold">{m.name}</div>
                <code className="text-[11px] text-muted">{m.file}</code>
              </div>
              <p className="mt-2 text-sm text-slate-300">{m.role}</p>
              <div className="mt-3 flex flex-wrap gap-1">
                {m.uses.map((u) => (
                  <span key={u} className="rounded-md bg-white/5 px-2 py-0.5 text-[11px] text-slate-400">
                    {u}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === "Endpoints" && (
        <div className="card">
          <ul className="divide-y divide-line">
            {ENDPOINTS.map((e) => (
              <li key={e.method + e.path} className="flex items-center gap-3 py-2">
                <span className={`w-16 rounded px-2 py-0.5 text-center text-[11px] font-bold ${METHOD[e.method]}`}>{e.method}</span>
                <code className="flex-1 text-sm">{e.path}</code>
                <span className="text-xs text-muted">{e.tag}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {tab === "Variables" && (
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {ENV.map((g) => (
            <div key={g.group} className="card">
              <div className="label">{g.group}</div>
              <ul className="space-y-1.5">
                {g.vars.map((v) => (
                  <li key={v.name} className="flex items-center justify-between gap-2">
                    <code className="text-xs">{v.name}</code>
                    {v.note && <span className="text-[11px] text-emerald-300/80">{v.note}</span>}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}

      {tab === "Dependencias" && (
        <div className="card">
          <div className="label">requirements.txt · {REQUIREMENTS.length} paquetes</div>
          <div className="grid gap-1.5 sm:grid-cols-2 lg:grid-cols-3">
            {REQUIREMENTS.map((r) => {
              const splitIdx = r.search(/[>=<]/);
              const name = splitIdx > 0 ? r.slice(0, splitIdx) : r;
              const ver = splitIdx > 0 ? r.slice(splitIdx) : "";
              return (
                <div key={r} className="flex justify-between gap-2 rounded-md bg-ink/60 px-3 py-1.5 text-xs">
                  <span className="truncate">{name}</span>
                  <span className="shrink-0 text-muted">{ver}</span>
                </div>
              );
            })}
          </div>
          <p className="mt-3 text-xs text-emerald-300/80">
            Resuelto en v3.4: psycopg2-binary incluido para Postgres en Railway, google-genai moderno en lugar del SDK legacy, y google-ads removido por diseño (100% Meta Ads).
          </p>
        </div>
      )}
    </div>
  );
}
