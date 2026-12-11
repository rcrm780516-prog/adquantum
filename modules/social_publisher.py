"""
modules/social_publisher.py
AdQuantum v3.4 — Generador y Publicador Automático de Contenido Orgánico con IA.

Permite al usuario escribir un tema/objetivo, generar un paquete de publicaciones
listas para Facebook e Instagram (hook, copy persuasivo, hashtags, CTA, prompt visual
y horario sugerido) validadas contra COFEPRIS/Meta, y publicarlas o programarlas
directamente en su Página de Facebook mediante Meta Graph API.
"""

from __future__ import annotations

import base64
import json
import logging
import os
from datetime import datetime, timezone
from typing import Optional

import requests
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from modules.compliance import audit_campaign_compliance
from modules.config import get_meta_access_token, get_niche_benchmark, normalize_niche

load_dotenv()
logger = logging.getLogger(__name__)

META_API_VERSION = os.getenv("META_API_VERSION", "v21.0")
META_GRAPH_URL = f"https://graph.facebook.com/{META_API_VERSION}"


class SocialPostIdea(BaseModel):
    content_pillar: str = "Educación y Confianza"
    platform: str = "FACEBOOK"
    hook: str
    caption: str
    hashtags: list[str] = Field(default_factory=list)
    cta: str = "Envíanos un mensaje por WhatsApp para más información"
    image_prompt: str
    suggested_schedule: str = "Martes · 11:00 AM"


class _SocialPackPayload(BaseModel):
    posts: list[SocialPostIdea]


SOCIAL_SYSTEM_PROMPT = """
Eres el Director Creativo de Redes Sociales Orgánicas de AdQuantum by Virtuoso Growth Marketing.
Tu misión es crear publicaciones orgánicas de alto alcance y conversión para Facebook e Instagram en español LATAM/México.

REGLAS CLAVE:
1. Cada publicación debe tener un `content_pillar` distinto (ej. "Educativo / Mito vs Realidad", "Autoridad y Experiencia", "Solución y Llamado a la Acción", "Testimonio / Caso típico", "Preguntas Frecuentes").
2. El `hook` debe detener el scroll en las primeras 2 líneas sin usar clickbait prohibido.
3. En nichos de salud/médicos (MX): NUNCA prometas curas definitivas, "100% garantizado", ni ataques atributos personales directos ("¿Tienes dolor insoportable?"). Mantén un tono empático, educativo y ético compatible con COFEPRIS.
4. Incluye 4 a 6 `hashtags` relevantes (mezclando nicho + ciudad cuando haya ciudad).
5. Redacta `image_prompt` en inglés técnico para fotografía editorial/comercial limpia (`4:5 vertical, natural lighting, 8k, no text, no watermark`).
6. Sugiere un horario óptimo en `suggested_schedule` (ej. "Martes · 11:00 AM", "Jueves · 6:30 PM").
7. Devuelve ÚNICAMENTE JSON válido siguiendo exactamente el esquema indicado.
""".strip()


def _extract_json(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        parts = cleaned.split("```")
        if len(parts) >= 2:
            cleaned = parts[1]
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:]
    return json.loads(cleaned.strip())


def _build_local_social_pack(
    topic: str,
    niche: str,
    business_name: str,
    city: str,
    count: int,
    country: str,
) -> list[SocialPostIdea]:
    bm = get_niche_benchmark(niche)
    biz = business_name or f"tu especialista en {bm.display_name}"
    loc = f" en {city}" if city else ""
    city_tag = f"#{city.replace(' ', '')}" if city else "#Mexico"
    niche_tag = f"#{bm.key.replace('_', '').capitalize()}"
    cofepris_line = (
        "\n\nAgenda tu valoración con especialista certificado. Consulta disponibilidad."
        if bm.requires_cofepris and country.upper() == "MX"
        else "\n\nEscríbenos por mensaje directo o WhatsApp y con gusto te atendemos."
    )

    templates = [
        SocialPostIdea(
            content_pillar="Educación y Prevención",
            platform="FACEBOOK",
            hook=f"Lo que casi nadie te explica sobre {topic} (y cómo tomar una mejor decisión)",
            caption=(
                f"Cuando se trata de {topic}, contar con información clara desde el primer día marca toda la diferencia.\n\n"
                f"En {biz}{loc} acompañamos a cada persona con una valoración detallada, transparente y adaptada a sus objetivos reales."
                f"{cofepris_line}"
            ),
            hashtags=[niche_tag, city_tag, "#VirtuosoGrowth", "#Bienestar", "#AtencionProfesional"],
            cta="Envíanos mensaje directo para conocer horarios disponibles",
            image_prompt=f"Editorial commercial photography 4:5 vertical for {topic}, {bm.display_name}, modern trustworthy clinic or brand atmosphere, soft natural light, warm clean colors, 8k, no text, no logo, no watermark",
            suggested_schedule="Martes · 11:00 AM",
        ),
        SocialPostIdea(
            content_pillar="Autoridad y Proceso",
            platform="INSTAGRAM",
            hook=f"¿Cómo funciona nuestro protocolo paso a paso en {topic}?",
            caption=(
                f"La tranquilidad comienza cuando sabes exactamente qué esperar en tu visita.\n\n"
                f"1️⃣ Escuchamos tu caso y resolvemos todas tus dudas.\n"
                f"2️⃣ Realizamos una evaluación profesional completa.\n"
                f"3️⃣ Diseñamos un plan claro y personalizado para ti{loc}.\n\n"
                f"Conoce el enfoque de {biz}.{cofepris_line}"
            ),
            hashtags=[niche_tag, city_tag, "#Especialistas", "#Confianza", "#CalidadDeVida"],
            cta="Toca el botón de WhatsApp y reserva tu valoración esta semana",
            image_prompt=f"Clean lifestyle editorial photograph 4:5 vertical illustrating professional consultation for {topic}, warm human interaction, sunlit modern workspace, shallow depth of field, 8k, no text, no watermark",
            suggested_schedule="Jueves · 6:30 PM",
        ),
        SocialPostIdea(
            content_pillar="Disponibilidad y Acción",
            platform="FACEBOOK",
            hook=f"Esta semana abrimos nuevos espacios para atención en {topic}{loc}",
            caption=(
                f"Si llevabas tiempo posponiendo atender {topic}, este es un gran momento para dar el primer paso con acompañamiento profesional.\n\n"
                f"En {biz} priorizamos atención puntual, trato humano y seguimiento cercano.{cofepris_line}"
            ),
            hashtags=[niche_tag, city_tag, "#AgendaTuCita", "#AtencionPersonalizada", "#ResultadosReales"],
            cta="Comenta 'INFO' o mándanos WhatsApp para apartar tu horario",
            image_prompt=f"High-end minimalist 4:5 vertical social media hero photo representing {topic}, bright welcoming environment, authentic optimistic mood, crisp lighting, 8k, no logo, no text",
            suggested_schedule="Sábado · 10:30 AM",
        ),
        SocialPostIdea(
            content_pillar="Preguntas Frecuentes",
            platform="INSTAGRAM",
            hook=f"3 dudas frecuentes antes de empezar con {topic}",
            caption=(
                f"Antes de agendar, es completamente normal tener preguntas:\n\n"
                f"• ¿Cuánto dura la primera valoración?\n"
                f"• ¿Qué opciones personalizadas existen según mi caso?\n"
                f"• ¿Cómo funciona el seguimiento posterior?\n\n"
                f"En {biz}{loc} te explicamos cada detalle con claridad desde el primer contacto.{cofepris_line}"
            ),
            hashtags=[niche_tag, city_tag, "#PreguntasFrecuentes", "#Transparencia", "#Especialista"],
            cta="Déjanos tu duda en comentarios o por WhatsApp",
            image_prompt=f"Modern 4:5 vertical studio photography symbolizing clarity and expert guidance for {topic}, clean editorial lighting, soft neutral background, 8k, no text, no watermark",
            suggested_schedule="Lunes · 5:00 PM",
        ),
        SocialPostIdea(
            content_pillar="Beneficios y Estilo de Vida",
            platform="FACEBOOK",
            hook=f"Invertir a tiempo en {topic} se refleja en tu bienestar diario",
            caption=(
                f"Elegir atención profesional a tiempo te permite avanzar con seguridad y respaldo experto.\n\n"
                f"En {biz}{loc} combinamos experiencia, tecnología actual y trato cercano para ofrecerte una experiencia de primer nivel.{cofepris_line}"
            ),
            hashtags=[niche_tag, city_tag, "#BienestarDiario", "#CuidadoProfesional", "#AtencionDeCalidad"],
            cta="Solicita información y disponibilidad hoy mismo",
            image_prompt=f"Warm editorial lifestyle photograph 4:5 vertical celebrating everyday wellbeing connected to {topic}, golden hour natural light, authentic smile, 8k, no text, no watermark",
            suggested_schedule="Miércoles · 1:00 PM",
        ),
    ]
    return templates[: max(1, min(count, len(templates)))]


def generate_social_posts(
    topic: str,
    niche: str = "general",
    business_name: str = "",
    city: str = "",
    country: str = "MX",
    tone: str = "profesional, cercano y persuasivo",
    count: int = 3,
    ai_provider: str = "auto",
) -> dict:
    """Genera un calendario/paquete de publicaciones orgánicas con IA + auditoría COFEPRIS/Meta."""
    canonical_niche = normalize_niche(niche)
    safe_count = max(1, min(int(count), 5))
    bm = get_niche_benchmark(canonical_niche)

    user_prompt = (
        f"Genera exactamente {safe_count} publicaciones orgánicas para redes sociales.\n"
        f"- Tema / Qué quiere comunicar: {topic.strip()}\n"
        f"- Negocio / Marca: {business_name or 'Negocio cliente de Virtuoso'}\n"
        f"- Nicho: {bm.display_name} ({canonical_niche})\n"
        f"- Ciudad: {city or 'México'} ({country.upper()})\n"
        f"- Tono deseado: {tone}\n"
        f"- Requiere cuidado COFEPRIS: {'SÍ' if bm.requires_cofepris else 'NO'}\n"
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

    posts: list[SocialPostIdea] = []
    provider_used = "local_fallback"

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
                    system_instruction=SOCIAL_SYSTEM_PROMPT,
                    input=user_prompt,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": _SocialPackPayload.model_json_schema(),
                    },
                )
                if interaction.output_text:
                    data = _extract_json(interaction.output_text)
                    parsed = _SocialPackPayload(**data)
                    if parsed.posts:
                        posts = parsed.posts[:safe_count]
                        provider_used = "gemini-4-hydrogen"
                        break
            except Exception as exc:
                logger.warning("Gemini social_posts falló (%s); probando respaldo.", exc)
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
                    max_tokens=2200,
                    system=SOCIAL_SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": user_prompt}],
                )
                data = _extract_json(resp.content[0].text)
                parsed = _SocialPackPayload(**data)
                if parsed.posts:
                    posts = parsed.posts[:safe_count]
                    provider_used = "claude"
                    break
            except Exception as exc:
                logger.warning("Claude social_posts falló (%s); probando respaldo.", exc)
        else:
            posts = _build_local_social_pack(topic, canonical_niche, business_name, city, safe_count, country)
            provider_used = "local_fallback"
            break

    if not posts:
        posts = _build_local_social_pack(topic, canonical_niche, business_name, city, safe_count, country)
        provider_used = "local_fallback"

    enriched = []
    for item in posts:
        compliance = audit_campaign_compliance(
            niche=canonical_niche,
            ad_copies=[f"{item.hook}\n{item.caption}"],
            headlines=[item.hook],
            image_prompts=[item.image_prompt],
            product_description=topic,
            country=country,
        )
        row = item.model_dump()
        row["compliance_score"] = compliance.score
        row["compliance_status"] = compliance.status
        enriched.append(row)

    return {
        "niche": canonical_niche,
        "ai_provider": provider_used,
        "posts": enriched,
    }


def _resolve_page_access_token(page_id: str, user_or_system_token: str) -> str:
    """Obtiene el Page Access Token específico para publicar en la Página de Facebook."""
    try:
        resp = requests.get(
            f"{META_GRAPH_URL}/{page_id}",
            params={"fields": "access_token,name"},
            headers={"Authorization": f"Bearer {user_or_system_token}"},
            timeout=15,
        )
        if resp.status_code == 200:
            page_token = resp.json().get("access_token")
            if page_token:
                return page_token
    except Exception as exc:
        logger.warning("No se pudo obtener Page Access Token para %s (%s); se usará token principal.", page_id, exc)
    return user_or_system_token


def publish_to_facebook_page(
    page_id: str,
    message: str,
    image_b64: Optional[str] = None,
    scheduled_publish_time: Optional[datetime] = None,
    access_token: Optional[str] = None,
) -> dict:
    """
    Publica o programa una publicación orgánica en una Página de Facebook vía Meta Graph API.
    Si `scheduled_publish_time` se indica (UTC), usa `published=false` + `scheduled_publish_time`.
    """
    clean_page_id = (page_id or "").strip()
    if not clean_page_id:
        raise ValueError("Se requiere el ID de la Página de Facebook (page_id) para publicar.")

    base_token = (access_token or "").strip() or get_meta_access_token()
    page_token = _resolve_page_access_token(clean_page_id, base_token)
    headers = {"Authorization": f"Bearer {page_token}"}

    payload: dict = {}
    is_scheduled = False
    if scheduled_publish_time is not None:
        dt_utc = (
            scheduled_publish_time.replace(tzinfo=timezone.utc)
            if scheduled_publish_time.tzinfo is None
            else scheduled_publish_time.astimezone(timezone.utc)
        )
        unix_ts = int(dt_utc.timestamp())
        now_ts = int(datetime.now(timezone.utc).timestamp())
        if unix_ts < now_ts + 600:
            raise ValueError(
                "Meta requiere programar publicaciones al menos 10 minutos en el futuro."
            )
        payload["published"] = "false"
        payload["scheduled_publish_time"] = str(unix_ts)
        is_scheduled = True

    if image_b64:
        raw_b64 = image_b64.split(",", 1)[1] if "," in image_b64 else image_b64
        img_bytes = base64.b64decode(raw_b64)
        payload["caption"] = message
        resp = requests.post(
            f"{META_GRAPH_URL}/{clean_page_id}/photos",
            data=payload,
            files={"source": ("adquantum_post.png", img_bytes, "image/png")},
            headers=headers,
            timeout=35,
        )
    else:
        payload["message"] = message
        resp = requests.post(
            f"{META_GRAPH_URL}/{clean_page_id}/feed",
            data=payload,
            headers=headers,
            timeout=25,
        )

    data = resp.json() if resp.content else {}
    if resp.status_code >= 400 or "error" in data:
        err = data.get("error", {}) if isinstance(data, dict) else {}
        err_msg = err.get("message", f"HTTP {resp.status_code}")
        err_code = err.get("code")
        if err_code in {10, 200, 190} or "pages_manage_posts" in err_msg.lower() or "permission" in err_msg.lower():
            raise PermissionError(
                "Tu token actual de Meta Ads no tiene el permiso 'pages_manage_posts' para publicar en esta Página de Facebook. "
                "Activa el permiso 'pages_manage_posts' en Meta Business Suite → Usuarios del sistema → Generar token, "
                "o copia el post generado desde aquí con 1 clic."
            )
        raise RuntimeError(f"Error publicando en Facebook Page ({err_code}): {err_msg}")

    post_id = data.get("post_id") or data.get("id")
    return {
        "status": "SCHEDULED" if is_scheduled else "PUBLISHED",
        "meta_post_id": str(post_id) if post_id else None,
        "page_id": clean_page_id,
    }
