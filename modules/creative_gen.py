"""
modules/creative_gen.py
AdQuantum v3.2 — Motor de Generación Creativa Dual:
  1. OpenAI ChatGPT Image Engine (`gpt-image-1`) — ideal para creativos publicitarios con
     composición comercial, alto contraste, texto integrado limpio y edición con foto real.
  2. Google Gemini (`gemini-nano-banana-2.1` vía SDK oficial `google-genai` Interactions API) —
     respaldo y motor multi-referencia (hasta 14 imágenes).

Soporta multi-formato Meta Ads (`1:1`, `4:5`, `9:16`, `16:9`), generación paralela y
dirección de arte optimizada por nicho para Virtuoso Growth Marketing.
"""

from __future__ import annotations

import base64
import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from typing import Optional

import requests
from dotenv import load_dotenv
from PIL import Image

from modules.config import normalize_niche

load_dotenv()
logger = logging.getLogger(__name__)

DEFAULT_OPENAI_IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
DEFAULT_GEMINI_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-nano-banana-2.1")
DEFAULT_IMAGE_PROVIDER = os.getenv("IMAGE_DEFAULT_PROVIDER", "auto").strip().lower()

VALID_ASPECT_RATIOS = {"1:1", "4:5", "9:16", "16:9", "3:4", "4:3", "2:3", "3:2"}
VALID_IMAGE_SIZES = {"1K", "2K", "4K"}


def _detect_mime_type(image_bytes: bytes) -> str:
    """Valida que los bytes correspondan a una imagen real y devuelve su MIME type."""
    with Image.open(BytesIO(image_bytes)) as img:
        fmt = (img.format or "JPEG").upper()
    mapping = {
        "JPEG": "image/jpeg",
        "JPG": "image/jpeg",
        "PNG": "image/png",
        "WEBP": "image/webp",
    }
    if fmt not in mapping:
        raise ValueError(f"Formato de imagen no soportado: {fmt}. Usa PNG, JPEG o WEBP.")
    return mapping[fmt]


def _resolve_aspect_ratio(aspect_ratio: Optional[str], width: int, height: int) -> str:
    if aspect_ratio and aspect_ratio in VALID_ASPECT_RATIOS:
        return aspect_ratio
    if width == height:
        return "1:1"
    ratio = width / max(height, 1)
    if abs(ratio - 0.8) < 0.08:
        return "4:5"
    if ratio < 0.7:
        return "9:16"
    return "16:9"


def _aspect_ratio_to_openai_size(aspect_ratio: str) -> str:
    """Mapea relaciones de aspecto de Meta Ads a resoluciones nativas de `gpt-image-1`."""
    if aspect_ratio in {"9:16", "4:5", "3:4", "2:3"}:
        return "1024x1536"
    if aspect_ratio in {"16:9", "4:3", "3:2"}:
        return "1536x1024"
    return "1024x1024"


# ---------------------------------------------------------------------------
# Proveedor 1: OpenAI ChatGPT Image Engine (`gpt-image-1`)
# ---------------------------------------------------------------------------

def _generate_with_openai(
    prompt: str,
    aspect_ratio: str,
    reference_images_b64: Optional[list[str]] = None,
    quality: str = "high",
    model: Optional[str] = None,
) -> str:
    """
    Genera o edita un creativo publicitario usando OpenAI `gpt-image-1` (ChatGPT Image API).
    - Sin referencia: `POST https://api.openai.com/v1/images/generations`
    - Con referencia(s) (foto real del doctor/producto/logo): `POST https://api.openai.com/v1/images/edits`
    """
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("OPENAI_API_KEY no configurada en las variables de entorno.")

    chosen_model = model or DEFAULT_OPENAI_IMAGE_MODEL
    size = _aspect_ratio_to_openai_size(aspect_ratio)
    headers = {"Authorization": f"Bearer {api_key}"}
    timeout_s = int(os.getenv("OPENAI_IMAGE_TIMEOUT_S", "90"))

    refs = reference_images_b64 or []
    logger.info(
        "Generando creativo OpenAI [%s | %s -> %s | refs=%d] | prompt: %s...",
        chosen_model,
        aspect_ratio,
        size,
        len(refs),
        prompt[:80],
    )

    if refs:
        files = []
        for idx, ref_b64 in enumerate(refs[:4]):
            raw = base64.b64decode(ref_b64)
            mime = _detect_mime_type(raw)
            ext = mime.split("/")[-1].replace("jpeg", "jpg")
            files.append(("image[]", (f"ref_{idx}.{ext}", raw, mime)))

        data = {
            "model": chosen_model,
            "prompt": prompt,
            "size": size,
            "quality": quality,
        }
        response = requests.post(
            "https://api.openai.com/v1/images/edits",
            headers=headers,
            data=data,
            files=files,
            timeout=timeout_s,
        )
    else:
        payload = {
            "model": chosen_model,
            "prompt": prompt,
            "size": size,
            "quality": quality,
            "output_format": "jpeg",
        }
        response = requests.post(
            "https://api.openai.com/v1/images/generations",
            headers={**headers, "Content-Type": "application/json"},
            json=payload,
            timeout=timeout_s,
        )

    if response.status_code >= 400:
        logger.error("Error OpenAI Images API %d: %s", response.status_code, response.text[:400])
        if response.status_code == 429 and "credit_balance_exhausted" in response.text:
            raise RuntimeError(
                "Tu cuenta de OpenAI API no tiene créditos disponibles (es independiente de ChatGPT Plus). "
                "Agrega saldo en https://platform.openai.com/settings/organization/billing/ para generar imágenes con gpt-image-1."
            )
        response.raise_for_status()

    items = response.json().get("data") or []
    if not items or not items[0].get("b64_json"):
        raise RuntimeError("OpenAI no devolvió datos base64 de imagen.")

    image_b64 = items[0]["b64_json"]
    logger.info("Creativo OpenAI generado correctamente (%.1f KB)", len(image_b64) * 0.75 / 1024)
    return image_b64


# ---------------------------------------------------------------------------
# Proveedor 2: Google Gemini (`gemini-nano-banana-2.1` vía `google-genai`)
# ---------------------------------------------------------------------------

def _get_genai_client():
    """Inicializa el cliente oficial `google-genai` bajo demanda con timeout controlado."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("GEMINI_API_KEY no configurada en las variables de entorno.")

    from google import genai

    timeout_ms = int(os.getenv("GEMINI_IMAGE_TIMEOUT_MS", "45000"))
    return genai.Client(api_key=api_key, http_options={"timeout": timeout_ms})


def _generate_with_gemini(
    prompt: str,
    aspect_ratio: str,
    reference_images_b64: Optional[list[str]] = None,
    image_size: str = "1K",
    model: Optional[str] = None,
) -> str:
    """Genera imagen publicitaria con `gemini-nano-banana-2.1` vía Interactions API."""
    client = _get_genai_client()
    chosen_model = model or DEFAULT_GEMINI_IMAGE_MODEL
    chosen_size = image_size if image_size in VALID_IMAGE_SIZES else "1K"
    refs = (reference_images_b64 or [])[:14]

    logger.info(
        "Generando creativo Gemini [%s | %s | %s | refs=%d] | prompt: %s...",
        chosen_model,
        aspect_ratio,
        chosen_size,
        len(refs),
        prompt[:80],
    )

    if refs:
        input_payload: list[dict] = [{"type": "text", "text": prompt}]
        for ref_b64 in refs:
            raw_bytes = base64.b64decode(ref_b64)
            mime_type = _detect_mime_type(raw_bytes)
            input_payload.append({"type": "image", "data": ref_b64, "mime_type": mime_type})
    else:
        input_payload = prompt  # type: ignore[assignment]

    try:
        interaction = client.interactions.create(
            model=chosen_model,
            input=input_payload,
            response_format={
                "type": "image",
                "aspect_ratio": aspect_ratio,
                "image_size": chosen_size,
            },
        )
    except Exception as exc:
        err_text = str(exc)
        if "429" in err_text or "RESOURCE_EXHAUSTED" in err_text:
            raise RuntimeError(
                f"Cuota de generación de imágenes excedida (429) para '{chosen_model}'. "
                "Verifica el plan/facturación de tu API key en Google AI Studio o usa OpenAI gpt-image-1."
            ) from exc
        raise

    output_image = getattr(interaction, "output_image", None)
    if not output_image or not getattr(output_image, "data", None):
        raise RuntimeError(
            "Gemini no devolvió una imagen válida. Verifica el prompt, el modelo o GEMINI_API_KEY."
        )

    image_b64 = output_image.data
    logger.info("Creativo Gemini generado correctamente (%.1f KB)", len(image_b64) * 0.75 / 1024)
    return image_b64


# ---------------------------------------------------------------------------
# Interfaz unificada (OpenAI ChatGPT + Gemini con fallback inteligente)
# ---------------------------------------------------------------------------

def _resolve_provider_order(provider: Optional[str]) -> list[str]:
    pref = (provider or DEFAULT_IMAGE_PROVIDER or "auto").strip().lower()
    if pref in {"openai", "chatgpt", "gpt-image-1"}:
        return ["openai"]
    if pref in {"gemini", "nano-banana"}:
        return ["gemini"]
    # Modo "auto": prioriza OpenAI ChatGPT si OPENAI_API_KEY existe, con fallback a Gemini
    if os.getenv("OPENAI_API_KEY", "").strip():
        return ["openai", "gemini"]
    return ["gemini", "openai"]


def generate_ad_image(
    prompt: str,
    reference_image_b64: Optional[str] = None,
    reference_images_b64: Optional[list[str]] = None,
    width: int = 1080,
    height: int = 1080,
    aspect_ratio: Optional[str] = None,
    image_size: str = "1K",
    model: Optional[str] = None,
    provider: str = "auto",
) -> str:
    """
    Genera una imagen publicitaria usando OpenAI ChatGPT (`gpt-image-1`) o Gemini
    (`gemini-nano-banana-2.1`) con fallback automático en modo `auto`.
    """
    chosen_ratio = _resolve_aspect_ratio(aspect_ratio, width, height)
    refs: list[str] = []
    if reference_image_b64:
        refs.append(reference_image_b64)
    if reference_images_b64:
        refs.extend(reference_images_b64)

    order = _resolve_provider_order(provider)
    last_error: Optional[Exception] = None

    for engine in order:
        try:
            if engine == "openai":
                return _generate_with_openai(
                    prompt=prompt,
                    aspect_ratio=chosen_ratio,
                    reference_images_b64=refs,
                    model=model if provider in {"openai", "chatgpt"} else None,
                )
            return _generate_with_gemini(
                prompt=prompt,
                aspect_ratio=chosen_ratio,
                reference_images_b64=refs,
                image_size=image_size,
                model=model if provider in {"gemini", "nano-banana"} else None,
            )
        except Exception as exc:
            last_error = exc
            logger.warning("Proveedor de imagen '%s' falló (%s); evaluando respaldo.", engine, exc)

    raise RuntimeError(f"No se pudo generar el creativo con ningún proveedor: {last_error}") from last_error


def generate_campaign_creatives(
    image_prompts: list[str],
    reference_image_b64: Optional[str] = None,
    reference_images_b64: Optional[list[str]] = None,
    aspect_ratios: Optional[list[str]] = None,
    image_size: str = "1K",
    provider: str = "auto",
    max_workers: int = 3,
) -> list[dict]:
    """Genera múltiples creativos publicitarios en paralelo para Meta Ads."""
    ratios = aspect_ratios or ["1:1", "4:5", "9:16"]
    tasks: list[tuple[int, str, str]] = [
        (i, prompt, ratios[i % len(ratios)])
        for i, prompt in enumerate(image_prompts)
    ]

    results: list[Optional[dict]] = [None] * len(tasks)
    active_provider = _resolve_provider_order(provider)[0]
    active_model = DEFAULT_OPENAI_IMAGE_MODEL if active_provider == "openai" else DEFAULT_GEMINI_IMAGE_MODEL

    def _run_one(idx: int, prompt: str, ratio: str) -> dict:
        try:
            image_b64 = generate_ad_image(
                prompt=prompt,
                reference_image_b64=reference_image_b64,
                reference_images_b64=reference_images_b64,
                aspect_ratio=ratio,
                image_size=image_size,
                provider=provider,
            )
            return {
                "index": idx,
                "prompt": prompt,
                "aspect_ratio": ratio,
                "provider": active_provider,
                "model": active_model,
                "image_b64": image_b64,
                "status": "success",
            }
        except Exception as exc:
            logger.error("Error generando imagen %d (%s): %s", idx, ratio, exc)
            return {
                "index": idx,
                "prompt": prompt,
                "aspect_ratio": ratio,
                "provider": active_provider,
                "model": active_model,
                "image_b64": None,
                "status": "error",
                "error": str(exc),
            }

    if len(tasks) <= 1 or max_workers <= 1:
        for idx, prompt, ratio in tasks:
            results[idx] = _run_one(idx, prompt, ratio)
    else:
        with ThreadPoolExecutor(max_workers=min(max_workers, len(tasks))) as executor:
            future_map = {
                executor.submit(_run_one, idx, prompt, ratio): idx
                for idx, prompt, ratio in tasks
            }
            for future in as_completed(future_map):
                idx = future_map[future]
                results[idx] = future.result()

    final_results = [r for r in results if r is not None]
    successful = sum(1 for r in final_results if r["status"] == "success")
    logger.info("Generación completada: %d/%d creativos exitosos.", successful, len(image_prompts))
    return final_results


NICHE_VISUAL_MODIFIERS: dict[str, str] = {
    "dermatología": (
        "high-converting Meta Ads creative photography, luxury medical aesthetics, clinical clean environment, "
        "soft diffused lighting, radiant natural skin, trustworthy medical branding, editorial ad layout"
    ),
    "odontología": (
        "high-converting Meta Ads dental clinic creative, bright hygienic environment, confident warm smile, "
        "navy and white clinical accents, crisp studio lighting, agency-grade advertising visual"
    ),
    "traumatología": (
        "high-converting Meta Ads orthopedic and sports medicine creative, authoritative compassionate specialist, "
        "modern bright hospital environment, steel blue and crisp white palette, clear focal hierarchy"
    ),
    "pediatría": (
        "warm empathetic pediatric clinic advertising photography, soft pastel tones, natural daylight, "
        "safe family-friendly atmosphere, high-trust healthcare visual"
    ),
    "otorrinolaringología": (
        "professional clinical ENT specialist advertising photography, crisp white and teal tones, "
        "modern diagnostic precision, trustworthy healthcare brand"
    ),
    "urología": (
        "refined trustworthy medical advertising photography, calm modern consultation room, "
        "deep navy and warm neutral palette, authoritative specialist branding"
    ),
    "medicina_general": (
        "preventive healthcare editorial advertising photography, welcoming bright medical clinic, "
        "human connection, crisp clean tones, trustworthy clinical brand"
    ),
    "spa": (
        "luxury wellness Meta Ads editorial photography, serene zen atmosphere, soft warm candlelight, "
        "organic linen and stone textures, premium spa campaign aesthetic"
    ),
    "real_estate": (
        "luxury architectural advertising photography, golden hour lighting, immaculate contemporary facade, "
        "aspirational residential lifestyle, ultra sharp wide angle"
    ),
    "ecommerce": (
        "high-converting D2C performance ad photography, bold clean studio lighting, crisp shadows, "
        "scroll-stopping commercial hero shot"
    ),
    "general": (
        "agency-grade performance advertising photography, crisp studio lighting, strong focal point, "
        "scroll-stopping Meta Ads composition"
    ),
}


def enhance_prompt_for_niche(base_prompt: str, niche: str) -> str:
    """Enriquece el prompt con directrices publicitarias específicas del nicho."""
    canonical = normalize_niche(niche)
    modifier = NICHE_VISUAL_MODIFIERS.get(canonical, NICHE_VISUAL_MODIFIERS["general"])
    return f"{base_prompt.strip()}, {modifier}"
