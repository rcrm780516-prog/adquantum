const raw = (import.meta.env.VITE_API_URL as string | undefined) ?? "";

export const ENV = {
  API_URL: raw.replace(/\/+$/, ""),
} as const;

if (!ENV.API_URL) {
  console.error("[AdQuantum] VITE_API_URL no está definida: el frontend no puede llegar al API.");
}
