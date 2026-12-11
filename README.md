# AdQUANTUM v3.1 — Meta Ads Autonomous Engine (by Virtuoso Growth Marketing)

**Motor Autónomo 100% enfocado en Meta Ads (Facebook, Instagram, Reels, Stories y Leads/WhatsApp).**

Diseñado para dar a **Virtuoso Growth Marketing** una plataforma ágil, escalable y rentable de adquisición de leads y optimización creativa en Meta Ads *(mientras Google Ads se ofrece aparte como upgrade premium operado por el equipo especialista de Virtuoso)*.

---

## Capacidades Principales (v3.1)

1. **Estrategia Meta Ads con RAG Real (`modules/brief_processor.py` + `modules/vector_db.py`)**
   - Inyecta patrones ganadores reales de Meta Ads desde **Qdrant** (`market_intelligence`, con IDs determinísticos UUIDv5 y respaldo vectorial local automático).
   - Motor principal **Gemini 4 (`gemini-4-hydrogen`)** con respaldo automático de **Claude** y fallback local.
   - Entrega en un solo paso: estructura Meta Ads (`OUTCOME_LEADS` / `OUTCOME_SALES`), segmentación y ubicaciones (`Feed`, `Reels`, `Stories`), 3 variantes de copy AIDA/PAS, 3 prompts visuales (`1:1`, `4:5`, `9:16`), auditoría COFEPRIS/Meta y proyección financiera a 30 días.

2. **Escudo de Cumplimiento COFEPRIS + Meta Ads (`modules/compliance.py`)**
   - Audita automáticamente copys, titulares y prompts antes del lanzamiento para evitar rechazos o bloqueos de cuenta.
   - Detecta `special_ad_categories` (`HOUSING`, `CREDIT`, `EMPLOYMENT`), atributos personales prohibidos por Meta, promesas médicas prohibidas por **COFEPRIS** y riesgos de *antes y después*.

3. **Simulador Financiero Meta Ads (`modules/kpi_forecaster.py`)**
   - Proyecta escenarios **Conservador / Esperado / Optimista** a 30 días con reparto Feed (`1:1`/`4:5`) vs Reels/Stories (`9:16`) usando benchmarks MX/LATAM para 11 nichos clave de Virtuoso.

4. **Estudio Creativo Multi-Formato (`modules/creative_gen.py`)**
   - SDK oficial **`google-genai`** con **`gemini-nano-banana-2.1`**, generación paralela multi-formato (`1:1`, `4:5`, `9:16`, `16:9`) y fusión multi-referencia (hasta 14 imágenes).

5. **Trading Multi-Cliente Seguro en Meta (`modules/meta_trader.py`)**
   - 100% thread-safe (sin mutar variables de entorno globales), crea flujo completo `Campaign -> AdSet -> AdCreative -> Ad` en estado `PAUSED`, aplica `special_ad_categories`, usa `Authorization: Bearer` e incluye diagnóstico en vivo (`GET /api/meta/status`).

6. **Motor RL Dual (`LEAD_GEN` + `ROAS`), Fatiga y Creative Swap (`modules/rl_monitor.py`)**
   - Protege la fase de aprendizaje (`LEARNING`), evalúa CPL, CTR, frecuencia/fatiga creativa (0-100) y ROAS.
   - Propuestas de **Creative Swap** con aprobación humana (`SwapProposal`), bitácora (`OptimizationLog`) y flywheel hacia Vector DB (`POST /api/campaigns/{id}/promote-winner`).

7. **Command Center UI Integrado (`/app`)**
   - Disponible en `http://127.0.0.1:8000/app` (y OpenAPI Swagger en `/docs`).

---

## Pruebas Automatizadas

```bash
pytest -v
```
