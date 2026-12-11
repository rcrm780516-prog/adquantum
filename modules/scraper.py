"""
modules/scraper.py
AdQuantum v3 — Scraper de Inteligencia Competitiva (Meta Ads Library API).

Mejoras sobre v2:
- Corrige el bug `TypeError` al comparar strings `lower_bound` de Meta con enteros.
- Deduplica anuncios repetidos entre keywords del mismo nicho.
- Expande `NICHE_KEYWORDS` a todos los nichos reales de Virtuoso (odontología,
  traumatología, medicina_general, dermatología, pediatría, ORL, urología, spa,
  real_estate, ecommerce).
- Usa `Authorization: Bearer` y normaliza nichos automáticamente.
"""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from urllib.parse import quote_plus

import requests
from dotenv import load_dotenv

from modules.config import get_meta_access_token, normalize_niche
from modules.vector_db import AdPattern, index_ad_pattern, init_collection

load_dotenv()
logger = logging.getLogger(__name__)

META_API_VERSION = os.getenv("META_API_VERSION", "v21.0")
META_GRAPH_URL = f"https://graph.facebook.com/{META_API_VERSION}"

NICHE_KEYWORDS: dict[str, list[str]] = {
    "dermatología": ["dermatólogo", "dermatología", "tratamiento piel", "cuidado facial", "láser dermatológico"],
    "odontología": ["dentista", "clínica dental", "muelas del juicio", "implantes dentales", "ortodoncia"],
    "traumatología": ["traumatólogo", "ortopedista", "cirugía de rodilla", "lesiones deportivas", "prótesis rodilla"],
    "pediatría": ["pediatra", "pediatría", "consulta pediátrica", "salud infantil"],
    "otorrinolaringología": ["otorrino", "otorrinolaringólogo", "sinusitis", "cirugía nariz"],
    "urología": ["urólogo", "urología", "check up urológico", "salud masculina"],
    "medicina_general": ["check up médico", "consulta médica", "clínica preventiva", "laboratorio clínico"],
    "spa": ["spa", "masaje relajante", "bienestar", "tratamiento facial spa"],
    "real_estate": ["casa en venta", "departamentos preventa", "bienes raíces", "desarrollo residencial"],
    "ecommerce": ["envío gratis méxico", "tienda online", "descuento lanzamiento", "compra en línea"],
}


def _safe_int(value, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def fetch_competitor_ads(
    keywords: list[str],
    country: str = "MX",
    ad_type: str = "ALL",
    limit: int = 20,
    min_days_active: int = 30,
) -> list[dict]:
    """Consulta Meta Ads Library API y deduplica anuncios ganadores por ID."""
    token = get_meta_access_token()
    headers = {"Authorization": f"Bearer {token}"}
    seen_ids: set[str] = set()
    all_ads: list[dict] = []

    now_utc = datetime.now(timezone.utc)
    cutoff_date = now_utc - timedelta(days=min_days_active)

    for keyword in keywords:
        params = {
            "ad_type": ad_type,
            "ad_reached_countries": f'["{country.upper()}"]',
            "search_terms": keyword,
            "fields": (
                "id,ad_creation_time,ad_delivery_start_time,"
                "ad_snapshot_url,page_name,page_id,"
                "impressions,spend,demographic_distribution,"
                "ad_creative_bodies,ad_creative_link_captions,"
                "ad_creative_link_descriptions,ad_creative_link_titles"
            ),
            "limit": limit,
        }

        response = requests.get(
            f"{META_GRAPH_URL}/ads_archive",
            params=params,
            headers=headers,
            timeout=30,
        )

        if response.status_code != 200:
            err_text = response.text[:250]
            logger.warning(
                "Error Ads Library para '%s': %d — %s",
                keyword,
                response.status_code,
                err_text,
            )
            # Si la app aún no tiene autorización de Meta Ads Library API (code 10 / subcode 2332002),
            # cortar de inmediato sin repetir requests innecesarios.
            if '"code":10' in err_text or "2332002" in err_text:
                raise PermissionError(
                    "Meta Ads Library API requiere verificación de identidad en facebook.com/ads/library/api. "
                    "Se usaron los patrones ganadores de Virtuoso Vector DB y se generó enlace directo a Meta Ads Library."
                )
            continue

        ads = response.json().get("data", [])
        for ad in ads:
            ad_id = str(ad.get("id", ""))
            if ad_id and ad_id in seen_ids:
                continue

            start_str = ad.get("ad_delivery_start_time", "")
            if start_str:
                try:
                    start_date = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
                    if start_date.tzinfo is None:
                        start_date = start_date.replace(tzinfo=timezone.utc)
                    if start_date > cutoff_date:
                        continue
                    ad["_days_running"] = max(min_days_active, (now_utc - start_date).days)
                except ValueError:
                    ad["_days_running"] = min_days_active
            else:
                ad["_days_running"] = min_days_active

            if ad_id:
                seen_ids.add(ad_id)
            all_ads.append(ad)

        logger.info("Keyword '%s': %d anuncios recibidos.", keyword, len(ads))
        time.sleep(0.5)

    logger.info("Total anuncios únicos de competidores: %d", len(all_ads))
    return all_ads


def _extract_text_from_ad(ad: dict) -> str:
    texts: list[str] = []
    for key in ("ad_creative_bodies", "ad_creative_link_titles", "ad_creative_link_descriptions"):
        val = ad.get(key)
        if isinstance(val, list):
            texts.extend(str(item).strip() for item in val if item)
    return " | ".join(texts)


def _infer_format(ad: dict) -> str:
    snapshot_url = str(ad.get("ad_snapshot_url", "")).lower()
    if "video" in snapshot_url:
        return "VIDEO"
    if "carousel" in str(ad).lower():
        return "CAROUSEL"
    return "IMAGE"


def _estimate_ctr_score(ad: dict) -> float:
    """Estima score normalizado (0-10) manejando valores string de Meta de forma segura."""
    impressions = ad.get("impressions") if isinstance(ad.get("impressions"), dict) else {}
    spend = ad.get("spend") if isinstance(ad.get("spend"), dict) else {}

    imp_min = _safe_int(impressions.get("lower_bound"), 0)
    spend_min = _safe_int(spend.get("lower_bound"), 0)

    if imp_min > 0 and spend_min > 0:
        ratio = imp_min / max(spend_min, 1)
        return min(round(max(4.0, ratio / 100.0), 1), 10.0)

    days_running = _safe_int(ad.get("_days_running"), 30)
    # Mayor longevidad sugiere mayor rentabilidad sostenida
    return min(9.5, round(6.0 + min(days_running, 120) / 35.0, 1))


def ingest_competitor_ads_to_vectordb(
    niche: str,
    country: str = "MX",
    min_days_active: int = 30,
    custom_keywords: Optional[list[str]] = None,
) -> int:
    """Pipeline completo: scraping -> transformación -> indexación en Vector DB."""
    canonical = normalize_niche(niche)
    keywords = custom_keywords or NICHE_KEYWORDS.get(canonical)
    if not keywords:
        raise ValueError(
            f"Nicho '{niche}' no reconocido y sin custom_keywords. Disponibles: {list(NICHE_KEYWORDS.keys())}"
        )

    init_collection()
    ads = fetch_competitor_ads(
        keywords=keywords,
        country=country,
        min_days_active=min_days_active,
    )

    indexed_count = 0
    for i, ad in enumerate(ads):
        ad_text = _extract_text_from_ad(ad)
        if not ad_text:
            continue

        pattern = AdPattern(
            id=f"meta_{canonical}_{ad.get('id', i)}",
            niche=canonical,
            platform="META",
            format=_infer_format(ad),
            days_running=_safe_int(ad.get("_days_running"), min_days_active),
            description=ad_text[:500],
            visual_style=f"Anuncio activo de {ad.get('page_name', 'competidor')} en {country.upper()}",
            ctr_score=_estimate_ctr_score(ad),
            payload={
                "page_name": ad.get("page_name"),
                "page_id": ad.get("page_id"),
                "snapshot_url": ad.get("ad_snapshot_url"),
                "source": "meta_ads_library",
                "ingested_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        try:
            index_ad_pattern(pattern)
            indexed_count += 1
        except Exception as exc:
            logger.error("Error indexando patrón %s: %s", pattern.id, exc)

    logger.info("Ingesta completada para '%s': %d/%d patrones.", canonical, indexed_count, len(ads))
    return indexed_count


def run_full_ingestion(country: str = "MX") -> dict:
    """Ejecuta ingesta para todos los nichos configurados."""
    summary: dict = {}
    start = datetime.now(timezone.utc)
    for niche in NICHE_KEYWORDS:
        try:
            count = ingest_competitor_ads_to_vectordb(niche=niche, country=country)
            summary[niche] = {"status": "success", "patterns_indexed": count}
        except Exception as exc:
            logger.error("Error en nicho %s: %s", niche, exc)
            summary[niche] = {"status": "error", "error": str(exc)}
        time.sleep(1)

    duration = int((datetime.now(timezone.utc) - start).total_seconds())
    logger.info("Ingesta completa finalizada en %ds.", duration)
    return summary


def research_competitor_ads(
    keywords: Optional[list[str]] = None,
    niche: str = "general",
    country: str = "MX",
    min_days_active: int = 14,
    limit_per_keyword: int = 8,
    max_results: int = 6,
    index_to_vectordb: bool = True,
) -> dict:
    """
    Consulta Meta Ads Library en vivo para encontrar anuncios ganadores del competidor,
    indexa hallazgos en Vector DB y hace fallback automático a patrones curados de Vector DB
    si Meta Ads Library no devuelve resultados o está limitado por permisos/cuota.
    """
    from modules.vector_db import search_winning_pattern

    canonical = normalize_niche(niche)
    clean_keywords = [k.strip() for k in (keywords or []) if k and k.strip()][:3]
    if not clean_keywords:
        clean_keywords = NICHE_KEYWORDS.get(canonical, [canonical])[:3]

    raw_ads: list[dict] = []
    ads_library_error: Optional[str] = None

    try:
        raw_ads = fetch_competitor_ads(
            keywords=clean_keywords,
            country=country,
            limit=limit_per_keyword,
            min_days_active=min_days_active,
        )
        # Si con min_days_active no hubo resultados recientes, probar con 0 días para traer anuncios activos
        if not raw_ads and min_days_active > 0:
            raw_ads = fetch_competitor_ads(
                keywords=clean_keywords[:2],
                country=country,
                limit=limit_per_keyword,
                min_days_active=0,
            )
    except Exception as exc:
        ads_library_error = str(exc)
        logger.warning("Meta Ads Library no disponible en tiempo real (%s); usando Vector DB.", exc)

    winners: list[dict] = []
    indexed_count = 0

    if raw_ads:
        if index_to_vectordb:
            try:
                init_collection()
            except Exception as exc:
                logger.warning("No se pudo inicializar Vector DB durante research: %s", exc)

        # Ordenar por longevidad y score estimado
        enriched = []
        for idx, ad in enumerate(raw_ads):
            ad_text = _extract_text_from_ad(ad)
            if not ad_text:
                continue
            days = _safe_int(ad.get("_days_running"), max(1, min_days_active))
            score = _estimate_ctr_score(ad)
            fmt = _infer_format(ad)
            titles = ad.get("ad_creative_link_titles")
            headline = titles[0] if isinstance(titles, list) and titles else ad.get("page_name", "Anuncio ganador")
            enriched.append(
                {
                    "id": str(ad.get("id") or f"meta_{idx}"),
                    "page_name": ad.get("page_name") or "Competidor en Meta",
                    "format": fmt,
                    "days_running": days,
                    "ctr_score": score,
                    "headline": str(headline)[:120],
                    "copy_excerpt": ad_text[:320],
                    "snapshot_url": ad.get("ad_snapshot_url"),
                    "source": "meta_ads_library",
                    "_raw": ad,
                }
            )

        enriched.sort(key=lambda item: (item["ctr_score"], item["days_running"]), reverse=True)
        for item in enriched[:max_results]:
            raw_item = item.pop("_raw")
            winners.append(item)
            if index_to_vectordb:
                try:
                    pattern = AdPattern(
                        id=f"meta_{canonical}_{item['id']}",
                        niche=canonical,
                        platform="META",
                        format=item["format"],
                        days_running=max(1, item["days_running"]),
                        description=item["copy_excerpt"],
                        visual_style=f"Anuncio activo de {item['page_name']} en {country.upper()}",
                        ctr_score=item["ctr_score"],
                        payload={
                            "page_name": raw_item.get("page_name"),
                            "page_id": raw_item.get("page_id"),
                            "snapshot_url": raw_item.get("ad_snapshot_url"),
                            "source": "meta_ads_library",
                            "ingested_at": datetime.now(timezone.utc).isoformat(),
                        },
                    )
                    index_ad_pattern(pattern)
                    indexed_count += 1
                except Exception as exc:
                    logger.warning("No se pudo indexar anuncio ganador %s: %s", item["id"], exc)

    source = "meta_ads_library"
    ads_library_url = (
        f"https://www.facebook.com/ads/library/?active_status=active&ad_type=all"
        f"&country={country.upper()}&q={quote_plus(clean_keywords[0])}&search_type=keyword_unordered"
    )
    if not winners:
        source = "vector_db_benchmark"
        query_text = " ".join(clean_keywords)
        patterns = search_winning_pattern(query_text, niche=canonical, top_k=max_results)
        for m in patterns:
            p = m.pattern
            payload = p.payload or {}
            winners.append(
                {
                    "id": p.id,
                    "page_name": payload.get("page_name") or f"Referente ganador ({p.niche})",
                    "format": p.format,
                    "days_running": p.days_running,
                    "ctr_score": p.ctr_score,
                    "headline": p.visual_style[:120],
                    "copy_excerpt": p.description[:320],
                    "snapshot_url": payload.get("snapshot_url") or ads_library_url,
                    "source": "vector_db_benchmark",
                }
            )

    return {
        "niche": canonical,
        "country": country.upper(),
        "keywords_used": clean_keywords,
        "source": source,
        "indexed_count": indexed_count,
        "ads_library_url": ads_library_url,
        "ads_library_note": ads_library_error,
        "competitor_ads": winners,
    }
