"""
modules/brief_processor.py
AdQuantum v3 — Motor Estratégico 100% Meta Ads (Gemini 4 + Claude + RAG Vector DB real).

Enfoque dedicado a Meta Ads (Facebook, Instagram, Reels, Stories y Click-to-WhatsApp / Leads):
- Inyecta patrones ganadores reales desde Vector DB (`market_intelligence`).
- Soporta Gemini (`gemini-4-hydrogen`) y Claude como respaldo automático.
- Genera configuración Meta Ads lista para lanzar (objetivo, embudo, ubicaciones,
  segmentación sugerida, `special_ad_categories`, 3 variantes AIDA/PAS y 3 prompts
  visuales por formato 1:1, 4:5 y 9:16).
- Incluye auditoría automática COFEPRIS + Meta Ads y proyección financiera a 30 días.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field

from modules.compliance import ComplianceReport, audit_campaign_compliance
from modules.config import get_niche_benchmark, normalize_niche
from modules.kpi_forecaster import KPIForecast, forecast_campaign_kpis

load_dotenv()
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Modelos de datos
# ---------------------------------------------------------------------------

class BriefInput(BaseModel):
    """Input del usuario/estratega desde el Command Center de Virtuoso."""
    product_name: str
    description: str
    target_audience: str
    budget_daily_usd: float = Field(gt=0)
    geo: str
    niche: str = "general"
    country: str = "MX"
    brand_colors: Optional[str] = None
    brand_style: Optional[str] = None
    avg_ticket_usd: Optional[float] = None
    reference_image_b64: Optional[str] = None
    ai_provider: str = "auto"               # "auto" | "gemini" | "claude" | "local"


class AdCopyVariant(BaseModel):
    angle: str                              # e.g. "Autoridad y Confianza", "Beneficio / Solución"
    framework: str                          # "AIDA" | "PAS" | "BAB"
    headline: str
    primary_text: str
    cta: str = "LEARN_MORE"


class MetaTargetingPlan(BaseModel):
    age_min: int = 25
    age_max: int = 65
    genders: list[int] = Field(default_factory=lambda: [1, 2])
    suggested_interests: list[str] = Field(default_factory=list)
    placements: list[str] = Field(default_factory=lambda: ["Facebook Feed", "Instagram Feed", "Reels", "Stories"])
    geo_radius_km: int = 20
    city_key: Optional[str] = None
    city_name: Optional[str] = None
    country: str = "MX"
    destination_recommendation: str = "WHATSAPP"


class AutoBriefDraft(BaseModel):
    """Brief completo generado automáticamente a partir de una sola frase del usuario."""
    product_name: str
    description: str
    target_audience: str
    niche: str = "general"
    geo: str = "México"
    country: str = "MX"
    budget_daily_usd: float = 20.0
    brand_colors: Optional[str] = None
    brand_style: Optional[str] = None
    search_keywords: list[str] = Field(default_factory=list)
    destination_recommendation: str = "WHATSAPP"
    ai_provider: str = "local_fallback"


class _AIStrategyPayload(BaseModel):
    """Esquema estricto esperado desde Gemini o Claude."""
    automated_campaign_setup: dict
    meta_targeting_plan: MetaTargetingPlan
    ad_copy_variants: list[AdCopyVariant]
    image_prompts: list[str]
    strategic_rationale: str
    ai_confidence_score: float


class CampaignStrategy(BaseModel):
    """Estrategia completa de Meta Ads devuelta por AdQuantum v3."""
    automated_campaign_setup: dict
    meta_targeting_plan: MetaTargetingPlan
    generative_creatives: dict
    ad_copy_variants: list[AdCopyVariant]
    strategic_rationale: str
    db_reference: str
    ai_confidence_score: float
    ai_provider: str
    image_prompts: list[str]
    ad_copies: list[str]
    compliance: Optional[ComplianceReport] = None
    kpi_forecast: Optional[KPIForecast] = None


# ---------------------------------------------------------------------------
# System Prompt 100% Meta Ads para Virtuoso Growth Marketing
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """
Eres el Director de Estrategia y Motor Autónomo de Meta Ads de AdQuantum by Virtuoso Growth Marketing.
Tu misión es transformar un brief comercial + patrones ganadores REALES de nuestra Vector DB en una campaña de Meta Ads (Facebook, Instagram, Reels, Stories y Leads/WhatsApp) lista para lanzar.

REGLAS ESTRATÉGICAS Y DE CUMPLIMIENTO:
1. Usa los PATRONES GANADORES REALES proporcionados en el contexto para fundamentar tu dirección visual y de copy (no inventes IDs falsos).
2. Reglas de presupuesto y embudo en Meta Ads:
   - Si budget_daily_usd < 50 → 100% conversión directa / leads (`OUTCOME_LEADS` o `OUTCOME_SALES`, etapa `CONVERSION`) para no fragmentar el aprendizaje del píxel/algoritmo.
   - Si 50 <= budget_daily_usd < 100 → embudo dual (`CONSIDERATION -> CONVERSION`).
   - Si budget_daily_usd >= 100 → embudo completo (`AWARENESS -> CONSIDERATION -> CONVERSION` + retargeting).
3. Cumplimiento estricto (CRÍTICO):
   - En nichos médicos/salud (MX): NUNCA prometas "cura definitiva", "100% garantizado", "sin riesgos" ni uses comparativas explícitas "antes y después".
   - NUNCA señales atributos personales directos del usuario ("¿Tienes acné?", "¿Sufres dolor?"). Usa enfoque empático y profesional en tercera persona.
   - En bienes raíces: declara `special_ad_categories: ["HOUSING"]`, `age_min: 18`, `age_max: 65`, y sin segmentación restrictiva.
4. Creativos Meta Multi-Formato:
   - Genera exactamente 3 `image_prompts` en inglés técnico para fotografía comercial ultra-limpia pensados para `1:1` (Feed), `4:5` (Feed vertical) y `9:16` (Reels/Stories) (`no logo, no text, no watermark, commercial photography, 8k`).
   - Genera exactamente 3 `ad_copy_variants` en español neutro/LATAM con ángulos distintos (Autoridad/Confianza, Beneficio/Solución y Valoración/Disponibilidad) bajo fórmulas AIDA o PAS.
   - Usa CTAs reales de Meta Ads: `"LEARN_MORE"`, `"SEND_WHATSAPP_MESSAGE"`, `"CONTACT_US"`, `"SIGN_UP"` o `"GET_QUOTE"`.
5. Devuelve ÚNICAMENTE JSON válido siguiendo exactamente el esquema indicado.
""".strip()


def _format_patterns_context(matched_patterns: list) -> tuple[str, str]:
    if not matched_patterns:
        return (
            "Sin patrones previos en Vector DB para este nicho; aplicar mejores prácticas de Virtuoso en Meta Ads.",
            "virtuoso_meta_benchmark",
        )

    lines = []
    for idx, item in enumerate(matched_patterns, start=1):
        p = item.pattern
        lines.append(
            f"{idx}. [ID: {p.id}] Formato={p.format} | "
            f"Días activo={p.days_running} | CTR Score={p.ctr_score}/10 | "
            f"Similitud={item.similarity_score:.2f}\n"
            f"   Descripción: {p.description}\n"
            f"   Estilo visual: {p.visual_style}"
        )
    return "\n".join(lines), matched_patterns[0].pattern.id


def _format_competitor_ads_context(competitor_ads: Optional[list[dict]]) -> str:
    if not competitor_ads:
        return "Sin anuncios adicionales de Meta Ads Library en esta consulta."
    lines = []
    for idx, ad in enumerate(competitor_ads[:5], start=1):
        lines.append(
            f"{idx}. [{ad.get('page_name', 'Competidor')}] Formato={ad.get('format', 'IMAGE')} | "
            f"Días activo={ad.get('days_running', 14)} | Score={ad.get('ctr_score', 7.5)}/10 | "
            f"Fuente={ad.get('source', 'meta_ads_library')}\n"
            f"   Copy ganador: {str(ad.get('copy_excerpt', ''))[:240]}"
        )
    return "\n".join(lines)


def _build_user_prompt(
    brief: BriefInput,
    patterns_context: str,
    competitor_ads_context: str = "",
) -> str:
    bm = get_niche_benchmark(brief.niche)
    competitor_block = (
        f"\n\nANUNCIOS GANADORES EN VIVO DE META ADS LIBRARY:\n{competitor_ads_context}"
        if competitor_ads_context
        else ""
    )
    return f"""
BRIEF DE CAMPAÑA META ADS (Virtuoso Growth Marketing):
- Producto / Servicio: {brief.product_name}
- Nicho canónico: {bm.key} ({bm.display_name}) | Categoría: {bm.category}
- Descripción: {brief.description}
- Audiencia objetivo: {brief.target_audience}
- Presupuesto diario Meta: ${brief.budget_daily_usd:.2f} USD
- Geografía: {brief.geo} (País: {brief.country})
- Colores de marca: {brief.brand_colors or 'Paleta limpia alineada al nicho'}
- Estilo de marca: {brief.brand_style or 'Profesional, moderno, alta confianza'}
- Benchmark CPL Meta MX: ${bm.meta_cpl_usd:.2f} USD | CTR Meta MX: {bm.meta_ctr_pct}%
- Requiere cuidado COFEPRIS: {'SÍ' if bm.requires_cofepris else 'NO'}

PATRONES GANADORES REALES DE VECTOR DB (market_intelligence):
{patterns_context}{competitor_block}

ESQUEMA JSON EXACTO REQUERIDO:
{{
  "automated_campaign_setup": {{
    "platform": "META_ADS",
    "budget_daily": <number>,
    "target_geo": "<geo>",
    "bid_strategy": "LOWEST_COST_WITHOUT_CAP",
    "optimization_goal": "LEAD_GENERATION | OFFSITE_CONVERSIONS",
    "objective": "OUTCOME_LEADS | OUTCOME_SALES",
    "special_ad_categories": [],
    "funnel_stages": ["CONVERSION"]
  }},
  "meta_targeting_plan": {{
    "age_min": 25,
    "age_max": 65,
    "genders": [1, 2],
    "suggested_interests": ["<interés 1>", "<interés 2>", "<interés 3>"],
    "placements": ["Facebook Feed", "Instagram Feed", "Reels", "Stories"],
    "geo_radius_km": 20
  }},
  "ad_copy_variants": [
    {{
      "angle": "<ángulo>",
      "framework": "AIDA",
      "headline": "<titular <= 45 chars>",
      "primary_text": "<copy persuasivo y compliant>",
      "cta": "LEARN_MORE"
    }}
  ],
  "image_prompts": ["<prompt 1:1>", "<prompt 4:5>", "<prompt 9:16>"],
  "strategic_rationale": "<explicación ejecutiva de por qué esta estructura maximiza leads/ROI en Meta, inspirada en los anuncios ganadores>",
  "ai_confidence_score": <número entre 85.0 y 98.5>
}}
""".strip()


def _extract_json_dict(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        parts = cleaned.split("```")
        if len(parts) >= 2:
            cleaned = parts[1]
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:]
    return json.loads(cleaned.strip())


def _call_claude(user_prompt: str) -> dict:
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("ANTHROPIC_API_KEY no configurada.")

    import anthropic

    default_headers = {}
    workspace_id = os.getenv("ANTHROPIC_WORKSPACE_ID", "").strip()
    if workspace_id:
        default_headers["anthropic-workspace-id"] = workspace_id

    client = anthropic.Anthropic(api_key=api_key, default_headers=default_headers or None)
    model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
    response = client.messages.create(
        model=model,
        max_tokens=2600,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return _extract_json_dict(response.content[0].text)


def _call_gemini(user_prompt: str) -> dict:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("GEMINI_API_KEY no configurada.")

    from google import genai

    client = genai.Client(api_key=api_key)
    model = os.getenv("GEMINI_STRATEGY_MODEL", "gemini-4-hydrogen")
    interaction = client.interactions.create(
        model=model,
        system_instruction=SYSTEM_PROMPT,
        input=user_prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": _AIStrategyPayload.model_json_schema(),
        },
    )
    if not interaction.output_text:
        raise RuntimeError("Gemini no devolvió salida JSON.")
    return _extract_json_dict(interaction.output_text)


def _build_local_fallback(brief: BriefInput, top_pattern_style: str) -> dict:
    bm = get_niche_benchmark(brief.niche)
    if brief.budget_daily_usd < 50:
        stages = ["CONVERSION"]
    elif brief.budget_daily_usd < 100:
        stages = ["CONSIDERATION", "CONVERSION"]
    else:
        stages = ["AWARENESS", "CONSIDERATION", "CONVERSION"]

    special_cats = [bm.meta_special_category] if bm.meta_special_category else []
    cofepris_note = (
        "\nAtención por especialista certificado. Consulta disponibilidad y Cédula Profesional."
        if bm.requires_cofepris and brief.country.upper() == "MX"
        else ""
    )
    product = brief.product_name.strip()
    geo_short = brief.geo.replace("LOCAL:", "").strip()
    style = brief.brand_style or top_pattern_style or "clean modern editorial commercial photography"
    colors = brief.brand_colors or "balanced premium brand palette"

    return {
        "automated_campaign_setup": {
            "platform": "META_ADS",
            "budget_daily": brief.budget_daily_usd,
            "target_geo": brief.geo,
            "bid_strategy": "LOWEST_COST_WITHOUT_CAP",
            "optimization_goal": "LEAD_GENERATION" if bm.default_kpi_mode == "LEAD_GEN" else "OFFSITE_CONVERSIONS",
            "objective": "OUTCOME_LEADS" if bm.default_kpi_mode == "LEAD_GEN" else "OUTCOME_SALES",
            "special_ad_categories": special_cats,
            "funnel_stages": stages,
        },
        "meta_targeting_plan": {
            "age_min": 18 if special_cats else 28,
            "age_max": 65,
            "genders": [1, 2],
            "suggested_interests": [] if special_cats else [bm.display_name, "Salud y bienestar", geo_short],
            "placements": ["Facebook Feed", "Instagram Feed", "Reels", "Stories"],
            "geo_radius_km": 20,
        },
        "ad_copy_variants": [
            {
                "angle": "Autoridad y Confianza",
                "framework": "AIDA",
                "headline": f"{product[:34]} en {geo_short[:12]}".strip()[:45],
                "primary_text": (
                    f"Descubre una atención profesional con {product}. "
                    f"{brief.description.strip()} "
                    f"Ideal para {brief.target_audience.strip()} en {geo_short}. "
                    f"Agenda tu valoración personalizada hoy mismo.{cofepris_note}"
                ),
                "cta": "LEARN_MORE",
            },
            {
                "angle": "Beneficio y Claridad",
                "framework": "PAS",
                "headline": f"Agenda tu valoración: {product[:22]}",
                "primary_text": (
                    f"Tomar una decisión informada marca la diferencia. "
                    f"Con {product} obtienes acompañamiento cercano, tecnología actualizada y un plan a tu medida en {geo_short}. "
                    f"Solicita información directa por WhatsApp o formulario.{cofepris_note}"
                ),
                "cta": "SEND_WHATSAPP_MESSAGE",
            },
            {
                "angle": "Experiencia y Disponibilidad",
                "framework": "AIDA",
                "headline": f"Espacios disponibles · {product[:20]}",
                "primary_text": (
                    f"Conoce por qué cada vez más personas en {geo_short} eligen {product}. "
                    f"Protocolo transparente, atención humana y seguimiento continuo diseñado para {brief.target_audience.strip()}. "
                    f"Reserva tu cita esta semana.{cofepris_note}"
                ),
                "cta": "CONTACT_US",
            },
        ],
        "image_prompts": [
            f"High quality commercial photography, editorial Meta Feed 1:1 advertisement for {product}, {style}, {colors}, soft natural studio lighting, authentic trustworthy atmosphere, 8k resolution, no logo, no text, no watermark",
            f"Vertical 4:5 Meta Feed commercial photography showcasing {product} for {brief.target_audience}, {style}, {colors}, shallow depth of field, warm inviting lighting, 8k resolution, clean negative space, no logo, no text",
            f"Vertical 9:16 Reels and Stories hero visual for {product}, modern editorial framing, {style}, {colors}, crisp lighting, ultra-sharp details, conversion-focused composition, 8k resolution, no logo, no text, no watermark",
        ],
        "strategic_rationale": (
            f"Estrategia 100% Meta Ads optimizada para {bm.display_name} con presupuesto de ${brief.budget_daily_usd:.0f} USD/día "
            f"({', '.join(stages)}). Se combinan ubicaciones Feed (1:1 y 4:5) con Reels/Stories (9:16) para mantener el CPL "
            f"dentro del benchmark objetivo (${bm.meta_cpl_usd:.2f} USD)."
        ),
        "ai_confidence_score": 89.5,
    }


def process_brief(
    brief: BriefInput,
    matched_patterns: Optional[list] = None,
    competitor_ads: Optional[list[dict]] = None,
) -> CampaignStrategy:
    """Genera una estrategia completa de Meta Ads fundamentada en Vector DB, Meta Ads Library, Compliance y KPI Forecast."""
    canonical_niche = normalize_niche(brief.niche)
    brief_clean = brief.model_copy(update={"niche": canonical_niche})

    patterns = matched_patterns or []
    patterns_context, top_ref = _format_patterns_context(patterns)
    competitor_context = _format_competitor_ads_context(competitor_ads)
    top_style = patterns[0].pattern.visual_style if patterns else ""
    user_prompt = _build_user_prompt(brief_clean, patterns_context, competitor_context)

    provider_pref = (brief_clean.ai_provider or "auto").strip().lower()
    default_env_provider = os.getenv("AI_DEFAULT_PROVIDER", "gemini").strip().lower()
    data: Optional[dict] = None
    provider_used = "local_fallback"

    if provider_pref == "claude":
        providers_order = ["claude", "gemini", "local"]
    elif provider_pref == "gemini":
        providers_order = ["gemini", "claude", "local"]
    elif provider_pref == "local":
        providers_order = ["local"]
    elif default_env_provider == "claude":
        providers_order = ["claude", "gemini", "local"]
    else:
        providers_order = ["gemini", "claude", "local"]

    for provider in providers_order:
        if provider == "claude":
            try:
                data = _call_claude(user_prompt)
                provider_used = "claude"
                break
            except Exception as exc:
                logger.warning("Claude no disponible (%s); probando siguiente proveedor.", exc)
        elif provider == "gemini":
            try:
                data = _call_gemini(user_prompt)
                provider_used = "gemini-4-hydrogen"
                break
            except Exception as exc:
                logger.warning("Gemini no disponible (%s); probando siguiente proveedor.", exc)
        else:
            data = _build_local_fallback(brief_clean, top_style)
            provider_used = "local_fallback"
            break

    assert data is not None

    raw_variants = data.get("ad_copy_variants") or []
    variants: list[AdCopyVariant] = []
    for v in raw_variants:
        if isinstance(v, dict) and v.get("primary_text"):
            variants.append(
                AdCopyVariant(
                    angle=str(v.get("angle", "General")),
                    framework=str(v.get("framework", "AIDA")),
                    headline=str(v.get("headline", brief_clean.product_name))[:60],
                    primary_text=str(v.get("primary_text", "")),
                    cta=str(v.get("cta", "LEARN_MORE")),
                )
            )

    legacy_creatives = data.get("generative_creatives") or {}
    image_prompts = [
        str(p).strip()
        for p in (data.get("image_prompts") or legacy_creatives.get("image_prompts") or [])
        if str(p).strip()
    ]
    ad_copies = [v.primary_text for v in variants] or [
        str(c).strip() for c in legacy_creatives.get("ad_copies", []) if str(c).strip()
    ]

    setup = dict(data.get("automated_campaign_setup") or {})
    setup["platform"] = "META_ADS"
    raw_targeting = dict(data.get("meta_targeting_plan") or {})
    raw_targeting["geo_radius_km"] = max(17, int(raw_targeting.get("geo_radius_km") or 20))
    raw_targeting["country"] = brief_clean.country.upper()
    targeting_plan = MetaTargetingPlan(**raw_targeting)

    compliance = audit_campaign_compliance(
        niche=canonical_niche,
        ad_copies=ad_copies,
        headlines=[v.headline for v in variants],
        image_prompts=image_prompts,
        product_description=f"{brief_clean.product_name} {brief_clean.description}",
        country=brief_clean.country,
    )

    if compliance.special_ad_categories:
        existing_cats = set(setup.get("special_ad_categories") or [])
        setup["special_ad_categories"] = sorted(existing_cats.union(compliance.special_ad_categories))
        targeting_plan.age_min = 18
        targeting_plan.age_max = 65
        targeting_plan.genders = [1, 2]

    forecast = forecast_campaign_kpis(
        niche=canonical_niche,
        budget_daily_usd=brief_clean.budget_daily_usd,
        avg_ticket_usd=brief_clean.avg_ticket_usd,
    )

    raw_conf = float(data.get("ai_confidence_score", 88.0))
    if patterns:
        raw_conf = min(98.5, raw_conf + 2.0)
    if compliance.status == "BLOCKED":
        raw_conf = min(raw_conf, 72.0)
    confidence = round(max(50.0, min(99.5, raw_conf)), 1)

    strategy = CampaignStrategy(
        automated_campaign_setup=setup,
        meta_targeting_plan=targeting_plan,
        generative_creatives={
            "format": "META_MULTI_ASPECT_PACK",
            "recommended_aspect_ratios": ["1:1", "4:5", "9:16"],
            "image_prompts": image_prompts,
            "ad_copies": ad_copies,
        },
        ad_copy_variants=variants,
        strategic_rationale=str(data.get("strategic_rationale", "")),
        db_reference=top_ref,
        ai_confidence_score=confidence,
        ai_provider=provider_used,
        image_prompts=image_prompts,
        ad_copies=ad_copies,
        compliance=compliance,
        kpi_forecast=forecast,
    )

    logger.info(
        "Estrategia Meta Ads generada [%s] | nicho=%s | confianza=%.1f%% | compliance=%s (%d) | patrón=%s",
        provider_used,
        canonical_niche,
        strategy.ai_confidence_score,
        compliance.status,
        compliance.score,
        strategy.db_reference,
    )
    return strategy


# ---------------------------------------------------------------------------
# 1-Prompt Auto-Brief Generator + Auto-Targeting Resolver (v3.4)
# ---------------------------------------------------------------------------

AUTO_BRIEF_SYSTEM_PROMPT = """
Eres el Director de Estrategia de AdQuantum by Virtuoso Growth Marketing.
Un emprendedor o médico acaba de escribir EN UNA SOLA FRASE qué quiere publicitar en Meta Ads.
Tu trabajo es convertir esa frase en un Brief de Campaña completo, profesional, específico y listo para lanzar.

Reglas:
1. Detecta el nicho canónico entre: traumatología, dermatología, odontología, pediatría, otorrinolaringología, urología, medicina_general, spa, real_estate, ecommerce, general.
2. Si el usuario menciona ciudad (ej. Mazatlán, Guadalajara, Monterrey, CDMX, Cancún), ponla en `geo` (ej. "LOCAL: Mazatlán, Sinaloa"). Si no menciona ciudad, usa el city_hint dado o "México".
3. Redacta una `description` comercial clara y atractiva (2-3 oraciones, 100% libre de promesas médicas prohibidas).
4. Define `target_audience` precisa (edad, perfil, necesidades en la ciudad).
5. Propón 2 a 3 `search_keywords` cortas en español para buscar anuncios ganadores de la competencia en Meta Ads Library (ej. ["traumatólogo rodilla", "ortopedista", "lesiones deportivas"]).
6. Recomienda `destination_recommendation`: "WHATSAPP" para negocios locales/médicos/servicios o "WEBSITE" para ecommerce.
7. Devuelve ÚNICAMENTE JSON válido siguiendo el esquema exacto.
""".strip()


class _AutoBriefPayload(BaseModel):
    product_name: str
    description: str
    target_audience: str
    niche: str = "general"
    geo: str = "México"
    country: str = "MX"
    budget_daily_usd: float = 20.0
    brand_colors: Optional[str] = None
    brand_style: Optional[str] = None
    search_keywords: list[str] = Field(default_factory=list)
    destination_recommendation: str = "WHATSAPP"


def _infer_niche_from_text(text: str, fallback: str = "general") -> str:
    lower = text.lower()
    mapping = [
        ("traumatología", ("rodilla", "traumat", "ortoped", "fractura", "hombro", "espalda", "lesion", "prótesis", "protesis", "artroscop")),
        ("dermatología", ("dermat", "acné", "acne", "piel", "botox", "láser", "laser", "manchas", "facial", "estética", "estetica")),
        ("odontología", ("dental", "dentista", "muela", "ortodoncia", "brackets", "implante dental", "sonrisa", "caries", "blanqueamiento")),
        ("pediatría", ("pediatr", "niños", "bebé", "bebe", "infantil", "vacunas")),
        ("otorrinolaringología", ("otorrino", "sinusitis", "nariz", "oído", "oido", "rinoplastia", "garganta")),
        ("urología", ("urólog", "urolog", "próstata", "prostata", "riñón", "rinon")),
        ("medicina_general", ("médic", "medic", "check up", "clínica", "clinica", "doctor", "consulta")),
        ("spa", ("spa", "masaje", "bienestar", "relajante", "holístico")),
        ("real_estate", ("casa", "departamento", "inmobiliaria", "terreno", "preventa", "bienes raíces", "bienes raices", "renta")),
        ("ecommerce", ("tienda online", "ecommerce", "envío a todo", "comprar en línea", "ropa", "tenis", "suplemento")),
    ]
    for niche_key, triggers in mapping:
        if any(t in lower for t in triggers):
            return niche_key
    return normalize_niche(fallback)


def _local_auto_brief_fallback(
    prompt_text: str,
    niche_hint: Optional[str],
    city_hint: Optional[str],
    country: str,
    budget_daily_usd: Optional[float],
) -> AutoBriefDraft:
    clean_prompt = prompt_text.strip()
    inferred_niche = _infer_niche_from_text(clean_prompt, niche_hint or "general")
    bm = get_niche_benchmark(inferred_niche)
    geo_val = f"LOCAL: {city_hint}" if city_hint else ("México" if country.upper() == "MX" else country.upper())
    product_name = clean_prompt[:75].rstrip(".,;:")
    if len(product_name) < 4:
        product_name = f"Campaña de {bm.display_name}"

    words = [w.strip(".,;:!?()\"'") for w in clean_prompt.split() if len(w.strip(".,;:!?()\"'")) >= 4]
    base_kw = bm.display_name.split("/")[0].strip().lower()
    keywords = [base_kw]
    if len(words) >= 2:
        keywords.append(" ".join(words[:2]).lower())
    if len(words) >= 4:
        keywords.append(" ".join(words[2:4]).lower())

    destination = "WEBSITE" if inferred_niche == "ecommerce" else "WHATSAPP"
    return AutoBriefDraft(
        product_name=product_name,
        description=(
            f"Promoción enfocada en {clean_prompt}. Atención profesional personalizada con enfoque "
            f"en generar conversaciones calificadas y citas en {geo_val}."
        ),
        target_audience=(
            f"Hombres y mujeres de 25 a 65 años en {geo_val} interesados en {bm.display_name.lower()} "
            f"que buscan atención confiable y respuesta rápida."
        ),
        niche=inferred_niche,
        geo=geo_val,
        country=country.upper(),
        budget_daily_usd=budget_daily_usd or 20.0,
        brand_colors="Azul profesional, blanco clínico y acento cálido" if bm.requires_cofepris else "Paleta moderna de alto contraste",
        brand_style="Editorial moderno, limpio, humano y de alta confianza",
        search_keywords=list(dict.fromkeys(keywords))[:3],
        destination_recommendation=destination,
        ai_provider="local_fallback",
    )


def generate_auto_brief_from_prompt(
    prompt_text: str,
    niche_hint: Optional[str] = None,
    city_hint: Optional[str] = None,
    country: str = "MX",
    budget_daily_usd: Optional[float] = None,
    ai_provider: str = "auto",
) -> AutoBriefDraft:
    """Convierte una sola frase del usuario en un Brief completo + keywords para Meta Ads Library."""
    user_msg = (
        f"SOLICITUD DEL USUARIO:\n\"{prompt_text.strip()}\"\n\n"
        f"CONTEXTO DEL PERFIL:\n"
        f"- Nicho sugerido del perfil: {niche_hint or 'no definido'}\n"
        f"- Ciudad sugerida del perfil: {city_hint or 'no definida'}\n"
        f"- País: {country.upper()}\n"
        f"- Presupuesto diario deseado (USD): {budget_daily_usd if budget_daily_usd else 'sugerir 20 USD'}\n"
    )

    pref = (ai_provider or "auto").strip().lower()
    default_env = os.getenv("AI_DEFAULT_PROVIDER", "gemini").strip().lower()
    if pref == "local":
        order = ["local"]
    elif pref == "claude":
        order = ["claude", "gemini", "local"]
    elif pref == "gemini":
        order = ["gemini", "claude", "local"]
    elif default_env == "claude":
        order = ["claude", "gemini", "local"]
    else:
        order = ["gemini", "claude", "local"]

    for provider in order:
        if provider == "gemini":
            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            if not api_key:
                continue
            try:
                from google import genai

                client = genai.Client(api_key=api_key)
                model = os.getenv("GEMINI_STRATEGY_MODEL", "gemini-4-hydrogen")
                interaction = client.interactions.create(
                    model=model,
                    system_instruction=AUTO_BRIEF_SYSTEM_PROMPT,
                    input=user_msg,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": _AutoBriefPayload.model_json_schema(),
                    },
                )
                if interaction.output_text:
                    raw = _extract_json_dict(interaction.output_text)
                    raw["niche"] = normalize_niche(raw.get("niche") or niche_hint)
                    if budget_daily_usd:
                        raw["budget_daily_usd"] = budget_daily_usd
                    raw["country"] = (raw.get("country") or country).upper()
                    return AutoBriefDraft(**raw, ai_provider="gemini-4-hydrogen")
            except Exception as exc:
                logger.warning("Gemini auto-brief falló (%s); usando siguiente proveedor.", exc)
        elif provider == "claude":
            api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
            if not api_key:
                continue
            try:
                import anthropic

                headers = {}
                ws = os.getenv("ANTHROPIC_WORKSPACE_ID", "").strip()
                if ws:
                    headers["anthropic-workspace-id"] = ws
                client = anthropic.Anthropic(api_key=api_key, default_headers=headers or None)
                resp = client.messages.create(
                    model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
                    max_tokens=1200,
                    system=AUTO_BRIEF_SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": user_msg}],
                )
                raw = _extract_json_dict(resp.content[0].text)
                raw["niche"] = normalize_niche(raw.get("niche") or niche_hint)
                if budget_daily_usd:
                    raw["budget_daily_usd"] = budget_daily_usd
                raw["country"] = (raw.get("country") or country).upper()
                return AutoBriefDraft(**raw, ai_provider="claude")
            except Exception as exc:
                logger.warning("Claude auto-brief falló (%s); usando siguiente proveedor.", exc)
        else:
            return _local_auto_brief_fallback(prompt_text, niche_hint, city_hint, country, budget_daily_usd)

    return _local_auto_brief_fallback(prompt_text, niche_hint, city_hint, country, budget_daily_usd)


def resolve_auto_targeting_city(geo: str, country: str = "MX") -> Optional[dict]:
    """
    Intenta resolver el city_key oficial de Meta Ads a partir de una cadena geo
    (ej. 'LOCAL: Mazatlán, Sinaloa' -> key='1535012', name='Mazatlán').
    Nunca lanza excepción si el token de Meta no está disponible.
    """
    if not geo:
        return None
    clean = geo.replace("LOCAL:", "").strip()
    city_query = clean.split(",")[0].strip()
    if not city_query or city_query.lower() in {"méxico", "mexico", "mx", "nacional", "todo méxico", "todo mexico"}:
        return None

    try:
        from modules.meta_trader import search_meta_cities

        matches = search_meta_cities(query=city_query, country_code=country.upper(), limit=3)
        if matches:
            top = matches[0]
            return {
                "city_key": str(top.get("key", "")),
                "city_name": f"{top.get('name', city_query)}, {top.get('region', '')}".strip(", "),
            }
    except Exception as exc:
        logger.info("No se pudo resolver city_key en vivo para '%s' (%s).", city_query, exc)
    return None
