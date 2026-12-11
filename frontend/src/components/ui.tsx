import type { ReactNode } from "react";

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

export function ErrorBox({ error }: { error: unknown }) {
  if (!error) return null;
  const msg = error instanceof Error ? error.message : String(error);
  return <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">{msg}</div>;
}

export function Spinner({ label }: { label?: string }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-current/30 border-t-current" />
      {label}
    </span>
  );
}

export function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="card">
      <div className="label">{label}</div>
      <div className="text-2xl font-semibold">{value}</div>
    </div>
  );
}

const HEALTH: Record<string, string> = {
  LEARNING: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  HEALTHY: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  WARNING: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  SWAP_TRIGGERED: "bg-red-500/15 text-red-300 border-red-500/30",
};
const HEALTH_LABEL: Record<string, string> = {
  LEARNING: "Aprendizaje",
  HEALTHY: "Sana",
  WARNING: "Alerta",
  SWAP_TRIGGERED: "Cambiar creativo",
};

export function Badge({ value }: { value: string | null }) {
  if (!value) return <span className="text-xs text-slate-500">Sin datos</span>;
  const cls = HEALTH[value] ?? "bg-white/5 text-slate-300 border-line";
  return <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${cls}`}>{HEALTH_LABEL[value] ?? value}</span>;
}

export const b64src = (b64: string) => (b64.startsWith("data:") ? b64 : `data:image/png;base64,${b64}`);
