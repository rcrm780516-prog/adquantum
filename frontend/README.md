# AdQuantum · Frontend

SPA en React 18 + Vite + TypeScript que consume AdQuantum API v2 (FastAPI, raíz del repo).

## Desarrollo
```bash
cd frontend
cp .env.example .env   # VITE_API_URL apunta al API
npm install
npm run dev            # http://localhost:5173 (ya permitido en CORS del API)
```

## Railway
Servicio `frontend` del proyecto *fulfilling-gentleness*:
- Root Directory: `/frontend`
- Build: `npm run build` · Start: `npm start` (serve con fallback SPA en `$PORT`)
- Variable: `VITE_API_URL` = URL pública del servicio `web` (se lee en build)
- En el servicio `web`, `FRONTEND_URL` debe apuntar a la URL pública de este servicio,
  y en Google Cloud el redirect autorizado es `<API>/auth/google/callback`.

## Flujo
`/login` → Google (vía API) → `/dashboard?token=` (se guarda y se borra de la URL)
→ `/onboarding` → `/brief` → `/creatives` → `/launch` (siempre crea campañas en PAUSA).
