/**
 * AdQuantum — Infraestructura en producción (v3.4 · diciembre 2026)
 * Adaptado al estado real de rcrm780516-prog/adquantum (100% Meta Ads + Publicaciones IA).
 * Solo datos: la vista está en InfraPage.tsx.
 */

export type Status = "ok" | "warn" | "missing";

export interface Commit {
  date: string;
  hash: string;
  title: string;
  kind: "infra" | "creativo" | "producto";
}

export interface StackItem {
  layer: string;
  tech: string;
  detail: string;
  status: Status;
}

export interface Module {
  file: string;
  name: string;
  role: string;
  uses: string[];
}

export interface Endpoint {
  method: "GET" | "POST" | "PATCH" | "DELETE";
  path: string;
  tag: "health" | "auth" | "clients" | "brief" | "intelligence" | "creatives" | "campaigns" | "social" | "optimization" | "admin";
}

export interface EnvGroup {
  group: string;
  vars: { name: string; note?: string }[];
}

export const SNAPSHOT = {
  title: "AdQuantum API",
  version: "3.4.0",
  repo: "rcrm780516-prog/adquantum",
  branch: "master",
  commit: "d8e32c3",
  updated: "2026-12-11",
  born: "2026-05-27",
  environment: "Railway Production",
  focus: "100% Meta Ads + IA Orgánica",
};

export const COMMITS: Commit[] = [
  { date: "2026-05-27", hash: "2d711b0", title: "AdQuantum MVP v2 — Initial commit", kind: "infra" },
  { date: "2026-05-27", hash: "5101438", title: "Railway Builder: Nixpacks → Railpack + Python 3.11", kind: "infra" },
  { date: "2026-05-29", hash: "c8a13e6", title: "Dra. Karla Verdugo — creativos rodilla (4:5, 1:1, 16:9)", kind: "creativo" },
  { date: "2026-05-31", hash: "b5ec42f", title: "DentalTX — creativos muelas del juicio", kind: "creativo" },
  { date: "2026-12-09", hash: "e7c5c04", title: "Frontend React 18 + Vite + Tailwind 4 + Google OAuth", kind: "producto" },
  { date: "2026-12-11", hash: "d8e32c3", title: "PR #1 · AdQuantum v3.4: Auto-Brief 1 frase, Meta Ads Library, Auto-Targeting y Publicaciones IA", kind: "producto" },
];

export const STACK: StackItem[] = [
  { layer: "Frontend", tech: "React 18 + Vite 5 + Tailwind 4", detail: "TypeScript · TanStack Query · Zustand · Railway Online", status: "ok" },
  { layer: "Backend", tech: "FastAPI + Uvicorn", detail: "Python 3.11 · main.py (v3.4.0) · Railway Railpack", status: "ok" },
  { layer: "Base de datos", tech: "PostgreSQL + SQLAlchemy 2.0", detail: "Postgres gestionado en Railway (psycopg2-binary + migración aditiva)", status: "ok" },
  { layer: "Vector DB", tech: "Qdrant v1.9.4", detail: "Servicio privado en Railway · colección market_intelligence sembrada", status: "ok" },
  { layer: "IA · Estrategia", tech: "Gemini 4 (gemini-4-hydrogen)", detail: "SDK google-genai (Interactions API) + respaldo Claude", status: "ok" },
  { layer: "IA · Imágenes", tech: "ChatGPT gpt-image-1 + Gemini", detail: "Motor dual 4:5 / 1:1 / 9:16 (requiere saldo API activo para generar)", status: "warn" },
  { layer: "Meta Ads", tech: "Graph API v21.0", detail: "Click-to-WhatsApp, ciudades Meta, PAUSED seguro · 16 cuentas activas", status: "ok" },
  { layer: "Ads Library & FB", tech: "Meta Ads Library + Pages API", detail: "Enlace directo + Vector DB; API en vivo requiere verificación/pages_manage_posts", status: "warn" },
  { layer: "Compliance & KPI", tech: "COFEPRIS + Simulador 30d", detail: "Auditoría médica/Meta automática + proyección conservador/esperado/optimista", status: "ok" },
  { layer: "Auth & Seguridad", tech: "Google OAuth + CSRF + scrypt", detail: "JWT firmado, CORS estricto a FRONTEND_URL, dev-login bloqueado en prod", status: "ok" },
  { layer: "Google Ads", tech: "Excluido por diseño", detail: "Servicio exclusivo operado manualmente por Virtuoso Growth Marketing", status: "ok" },
];

export const MODULES: Module[] = [
  { file: "brief_processor.py", name: "Auto-Brief & Estrategia", role: "Convierte 1 frase en brief completo, 3 copys AIDA/PAS y segmentación Meta automática", uses: ["Gemini 4", "RAG Qdrant", "Meta Cities"] },
  { file: "scraper.py", name: "Ads Library Spy", role: "Investiga anuncios ganadores en Meta Ads Library, indexa en Vector DB y genera enlaces directos", uses: ["Meta Ads Library", "Qdrant"] },
  { file: "social_publisher.py", name: "Publicaciones IA", role: "Genera packs orgánicos (hook, copy, hashtags, horario) y publica o programa en Facebook Pages", uses: ["Gemini 4", "Graph API v21"] },
  { file: "creative_gen.py", name: "Creativos Dual IA", role: "Genera anuncios 4:5, 1:1 y 9:16 con foto de referencia", uses: ["ChatGPT gpt-image-1", "Gemini Nano Banana"] },
  { file: "meta_trader.py", name: "Meta Trader", role: "Crea Campaign → AdSet → Creative → Ad thread-safe en PAUSA (Click-to-WhatsApp y Web)", uses: ["Graph API v21", "Cities API"] },
  { file: "rl_monitor.py", name: "Monitor RL & Swap", role: "Evalúa CPL, CTR, frecuencia y fase LEARNING; propone Creative Swaps con aprobación humana", uses: ["Meta Insights", "Vector DB"] },
  { file: "compliance.py", name: "COFEPRIS & Meta", role: "Audita textos y prompts contra reclamos médicos prohibidos y categorías especiales Meta", uses: ["COFEPRIS MX", "Meta Policies"] },
  { file: "kpi_forecaster.py", name: "Simulador KPI 30d", role: "Proyecta leads, CPL y retorno por nicho y mezcla Feed + Reels/Stories", uses: ["Benchmarks MX/LATAM"] },
  { file: "vector_db.py", name: "Vector DB", role: "Indexa y busca patrones ganadores con UUID determinista y respaldo local automático", uses: ["Qdrant 1.9.4", "TF-IDF fallback"] },
  { file: "database.py", name: "Base de Datos", role: "Clientes, cuentas Meta, campañas, creativos, logs RL, swaps y publicaciones sociales", uses: ["PostgreSQL", "SQLAlchemy 2.0", "Fernet"] },
  { file: "auth/google_auth.py", name: "Google OAuth", role: "Login con Google, estado CSRF firmado y emisión de sesiones JWT", uses: ["Google OAuth 2.0", "PyJWT"] },
  { file: "auth/password_auth.py", name: "Auth Contraseña", role: "Registro y login con contraseñas cifradas por scrypt y roles ADMIN/CLIENT", uses: ["scrypt", "PyJWT"] },
  { file: "config.py", name: "Config & Nichos", role: "11 benchmarks MX/LATAM, normalización de nichos y verificación segura de admin key", uses: ["Pydantic", "secrets"] },
];

export const ENDPOINTS: Endpoint[] = [
  { method: "GET", path: "/health", tag: "health" },
  { method: "GET", path: "/auth/google", tag: "auth" },
  { method: "GET", path: "/auth/google/callback", tag: "auth" },
  { method: "POST", path: "/auth/register", tag: "auth" },
  { method: "POST", path: "/auth/login", tag: "auth" },
  { method: "GET", path: "/auth/me", tag: "auth" },
  { method: "POST", path: "/api/clients/onboarding", tag: "clients" },
  { method: "POST", path: "/api/brief/auto-generate", tag: "brief" },
  { method: "POST", path: "/api/brief/process", tag: "brief" },
  { method: "POST", path: "/api/intelligence/research", tag: "intelligence" },
  { method: "GET", path: "/api/meta/cities", tag: "intelligence" },
  { method: "GET", path: "/api/niches", tag: "intelligence" },
  { method: "POST", path: "/api/compliance/audit", tag: "intelligence" },
  { method: "POST", path: "/api/forecast/kpi", tag: "intelligence" },
  { method: "POST", path: "/api/creatives/generate", tag: "creatives" },
  { method: "POST", path: "/api/creatives/upload-reference", tag: "creatives" },
  { method: "POST", path: "/api/campaigns/meta/launch", tag: "campaigns" },
  { method: "GET", path: "/api/campaigns", tag: "campaigns" },
  { method: "POST", path: "/api/campaigns/{id}/sync", tag: "optimization" },
  { method: "PATCH", path: "/api/campaigns/{id}/status", tag: "campaigns" },
  { method: "POST", path: "/api/campaigns/{id}/swap/propose", tag: "optimization" },
  { method: "POST", path: "/api/campaigns/{id}/swap/{pid}/resolve", tag: "optimization" },
  { method: "POST", path: "/api/campaigns/{id}/promote-winner", tag: "optimization" },
  { method: "POST", path: "/api/social/generate", tag: "social" },
  { method: "GET", path: "/api/social/posts", tag: "social" },
  { method: "POST", path: "/api/social/posts", tag: "social" },
  { method: "POST", path: "/api/social/posts/{id}/publish", tag: "social" },
  { method: "DELETE", path: "/api/social/posts/{id}", tag: "social" },
  { method: "GET", path: "/api/meta/status", tag: "admin" },
  { method: "POST", path: "/api/admin/seed-vectordb", tag: "admin" },
  { method: "POST", path: "/api/admin/rl-sweep", tag: "admin" },
  { method: "POST", path: "/api/admin/verify-account", tag: "admin" },
];

export const ENV: EnvGroup[] = [
  {
    group: "Inteligencia Artificial",
    vars: [
      { name: "GEMINI_API_KEY", note: "activo · Gemini 4" },
      { name: "AI_DEFAULT_PROVIDER", note: "gemini" },
      { name: "OPENAI_API_KEY", note: "gpt-image-1" },
      { name: "ANTHROPIC_API_KEY", note: "respaldo opcional" },
    ],
  },
  {
    group: "Meta Ads & Pages",
    vars: [
      { name: "VIRTUOSO_META_SYSTEM_TOKEN", note: "16 cuentas activas" },
      { name: "META_ACCESS_TOKEN", note: "fallback" },
      { name: "META_API_VERSION", note: "def. v21.0" },
    ],
  },
  {
    group: "Google OAuth",
    vars: [
      { name: "GOOGLE_CLIENT_ID", note: "App Web" },
      { name: "GOOGLE_CLIENT_SECRET" },
      { name: "GOOGLE_REDIRECT_URI", note: "callback Railway" },
    ],
  },
  {
    group: "Datos & Vector DB",
    vars: [
      { name: "DATABASE_URL", note: "Postgres Railway" },
      { name: "QDRANT_HOST", note: "red privada Railway" },
      { name: "QDRANT_PORT", note: "6333" },
      { name: "QDRANT_COLLECTION", note: "market_intelligence" },
    ],
  },
  {
    group: "Seguridad",
    vars: [
      { name: "JWT_SECRET_KEY", note: "producción 64B" },
      { name: "TOKEN_ENCRYPTION_KEY", note: "Fernet AES" },
      { name: "VIRTUOSO_ADMIN_KEY", note: "X-Admin-Key" },
    ],
  },
  {
    group: "Aplicación",
    vars: [
      { name: "FRONTEND_URL", note: "CORS estricto" },
      { name: "VITE_API_URL", note: "servicio frontend" },
      { name: "ENVIRONMENT", note: "production" },
    ],
  },
];

export const REQUIREMENTS = [
  "fastapi>=0.115.0,<1.0.0",
  "uvicorn[standard]>=0.30.1,<1.0.0",
  "python-dotenv>=1.0.1,<2.0.0",
  "pydantic>=2.7.1,<3.0.0",
  "anthropic>=0.40.0,<1.0.0",
  "google-genai>=3.5.0",
  "qdrant-client>=1.11.0,<2.0.0",
  "sqlalchemy>=2.0.31,<2.1.0",
  "psycopg2-binary>=2.9.9,<3.0.0",
  "cryptography>=42.0.8,<45.0.0",
  "pyjwt>=2.8.0,<3.0.0",
  "httpx>=0.27.0,<1.0.0",
  "requests>=2.32.3,<3.0.0",
  "python-multipart>=0.0.9,<1.0.0",
  "Pillow>=10.3.0,<12.0.0",
  "aiofiles>=23.2.1,<25.0.0",
  "pytest>=8.3.0,<9.0.0",
];

/** Flujo autónomo actual de AdQuantum v3.4, de izquierda a derecha. */
export const FLOW = [
  "Login Google",
  "1 Frase · Auto-Brief",
  "Espía Meta Ads Library",
  "Segmentación Meta",
  "Creativos ChatGPT / Gemini",
  "Lanzar Meta (PAUSA)",
  "Monitor RL & Swap",
  "Publicaciones IA",
];
