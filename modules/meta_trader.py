"""
modules/meta_trader.py
AdQuantum v3 — Motor de Trading Autónomo en Meta Ads (Thread-Safe & Multi-Cliente).

Mejoras críticas sobre v2:
- Elimina la condición de carrera por mutación de `os.environ["META_AD_ACCOUNT_ID"]`:
  todas las operaciones reciben `ad_account_id` explícito por llamada.
- Completa el flujo de publicación creando el objeto **Ad** (`POST /ads`) que enlaza
  `ad_set_id` + `creative_id` (en v2 el Ad Set quedaba vacío sin anuncios).
- Respeta `target_geo_country`, `special_ad_categories`, `optimization_goal` y coloca
  `bid_amount` en `/adsets` (no en `/campaigns`).
- Envía el token por cabecera `Authorization: Bearer` (nunca en query string).
- Añade `update_campaign_status`, `swap_ad_creative`, `verify_ad_account` y parser
  completo de insights (CTR, CPC, frecuencia, leads, CPL, ROAS) con reintentos.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Optional

import requests
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from modules.config import get_meta_access_token

load_dotenv()
logger = logging.getLogger(__name__)

META_API_VERSION = os.getenv("META_API_VERSION", "v21.0")
META_GRAPH_URL = f"https://graph.facebook.com/{META_API_VERSION}"


# ---------------------------------------------------------------------------
# Modelos de datos
# ---------------------------------------------------------------------------

class CampaignConfig(BaseModel):
    """Configuración de campaña para Meta Ads."""
    name: str
    budget_daily_cents: int = Field(ge=100)       # Meta maneja presupuesto en centavos
    target_geo_country: str = "MX"
    target_geo_cities: Optional[list[dict]] = None
    optimization_goal: str = "LEAD_GENERATION"
    bid_strategy: str = "LOWEST_COST_WITHOUT_CAP"
    bid_cap_cents: Optional[int] = None
    objective: str = "OUTCOME_LEADS"
    special_ad_categories: list[str] = Field(default_factory=list)


class AdSetConfig(BaseModel):
    """Configuración del Ad Set (soporta Leads, Web, Click-to-WhatsApp, Colonias/Pins y Multi-País)."""
    campaign_id: str
    name: str
    target_geo_country: str = "MX"
    target_geo_countries: Optional[list[str]] = None
    target_geo_cities: Optional[list[dict]] = None
    target_custom_locations: Optional[list[dict]] = None
    optimization_goal: str = "LEAD_GENERATION"
    billing_event: str = "IMPRESSIONS"
    destination_type: Optional[str] = None         # e.g. "WHATSAPP" | "WEBSITE"
    promoted_object: Optional[dict] = None         # e.g. {"page_id": "..."}
    daily_budget_cents: Optional[int] = None       # Opcional si se usa ABO en lugar de CBO
    bid_cap_cents: Optional[int] = None
    age_min: int = 25
    age_max: int = 65
    genders: list[int] = Field(default_factory=lambda: [1, 2])
    interests: Optional[list[dict]] = None
    special_ad_categories: list[str] = Field(default_factory=list)


class AdCreativeConfig(BaseModel):
    """Configuración del creativo de anuncio (soporta Link y Click-to-WhatsApp)."""
    name: str
    image_b64: Optional[str] = None
    image_url: Optional[str] = None
    image_hash: Optional[str] = None
    headline: str
    body_text: str
    call_to_action: str = "LEARN_MORE"             # "WHATSAPP_MESSAGE" para Click-to-WhatsApp
    destination_url: str = "https://api.whatsapp.com/send"
    page_id: str
    instagram_user_id: Optional[str] = None
    is_whatsapp: bool = False


# ---------------------------------------------------------------------------
# Helpers HTTP seguros y thread-safe
# ---------------------------------------------------------------------------

def _resolve_ad_account_id(ad_account_id: Optional[str] = None) -> str:
    acc = (ad_account_id or os.getenv("META_AD_ACCOUNT_ID") or "").strip()
    if not acc:
        raise EnvironmentError("ad_account_id de Meta requerido (o configura META_AD_ACCOUNT_ID).")
    return acc if acc.startswith("act_") else f"act_{acc}"


def _auth_headers(access_token: Optional[str] = None, json_content: bool = True) -> dict:
    headers = {"Authorization": f"Bearer {get_meta_access_token(access_token)}"}
    if json_content:
        headers["Content-Type"] = "application/json"
    return headers


def _request_with_retry(
    method: str,
    url: str,
    *,
    access_token: Optional[str] = None,
    json_payload: Optional[dict] = None,
    data_payload: Optional[dict] = None,
    params: Optional[dict] = None,
    max_retries: int = 3,
) -> dict:
    """Ejecuta llamadas a Meta Graph API con reintento exponencial para 429/5xx."""
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries):
        try:
            response = requests.request(
                method=method,
                url=url,
                json=json_payload,
                data=data_payload,
                params=params,
                headers=_auth_headers(access_token, json_content=json_payload is not None),
                timeout=30,
            )
            if response.status_code in {429, 500, 502, 503, 504} and attempt < max_retries - 1:
                sleep_s = 2 ** attempt
                logger.warning("Meta API HTTP %d; reintentando en %ds...", response.status_code, sleep_s)
                time.sleep(sleep_s)
                continue

            if response.status_code >= 400:
                logger.error("Error Meta API %d: %s", response.status_code, response.text[:400])
                response.raise_for_status()
            return response.json()
        except requests.HTTPError:
            raise
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)
            else:
                raise
    raise RuntimeError(f"Meta API falló tras {max_retries} intentos: {last_exc}")


# ---------------------------------------------------------------------------
# Verificación de cuenta y operaciones de campaña
# ---------------------------------------------------------------------------

def check_meta_connection(access_token: Optional[str] = None) -> dict:
    """
    Diagnostica el token de Meta Ads en vivo:
    - Verifica identidad (/me)
    - Revisa permisos otorgados (ads_management, ads_read, pages_read_engagement)
    - Descubre cuentas publicitarias y páginas de Facebook accesibles (tanto User como System User)
    """
    token = get_meta_access_token(access_token)
    headers = {"Authorization": f"Bearer {token}"}

    me_resp = requests.get(f"{META_GRAPH_URL}/me", params={"fields": "id,name"}, headers=headers, timeout=15)
    if me_resp.status_code != 200:
        return {
            "connected": False,
            "ready_to_launch": False,
            "error": me_resp.text[:300],
        }
    me = me_resp.json()
    uid = me.get("id", "")

    perms_resp = requests.get(f"{META_GRAPH_URL}/me/permissions", headers=headers, timeout=15)
    granted_perms = sorted(
        p["permission"]
        for p in (perms_resp.json().get("data", []) if perms_resp.status_code == 200 else [])
        if p.get("status") == "granted"
    )

    required_perms = ["ads_management", "ads_read"]
    missing_perms = [p for p in required_perms if p not in granted_perms]

    # Intentar listar cuentas publicitarias (primero /me/adaccounts, luego /{uid}/assigned_ad_accounts)
    ad_accounts = []
    for edge in ("me/adaccounts", f"{uid}/assigned_ad_accounts"):
        r = requests.get(
            f"{META_GRAPH_URL}/{edge}",
            params={"fields": "id,name,account_status,currency", "limit": 50},
            headers=headers,
            timeout=15,
        )
        if r.status_code == 200 and r.json().get("data"):
            ad_accounts = r.json()["data"]
            break

    # Intentar listar páginas de Facebook
    pages = []
    for edge in ("me/accounts", f"{uid}/assigned_pages"):
        r = requests.get(
            f"{META_GRAPH_URL}/{edge}",
            params={"fields": "id,name", "limit": 50},
            headers=headers,
            timeout=15,
        )
        if r.status_code == 200 and r.json().get("data"):
            pages = r.json()["data"]
            break

    return {
        "connected": True,
        "ready_to_launch": len(missing_perms) == 0 and len(ad_accounts) > 0,
        "identity": me,
        "granted_permissions": granted_perms,
        "missing_permissions": missing_perms,
        "ad_accounts": ad_accounts,
        "pages": pages,
    }


def search_meta_cities(query: str, country_code: str = "MX", limit: int = 8, access_token: Optional[str] = None) -> list[dict]:
    """Busca claves oficiales de ciudades en Meta Ads (ej. 'Mazatlán' -> key '1535012')."""
    if not query or len(query.strip()) < 2:
        return []
    data = _request_with_retry(
        "GET",
        f"{META_GRAPH_URL}/search",
        access_token=access_token,
        params={
            "type": "adgeolocation",
            "location_types": '["city"]',
            "q": query.strip(),
            "country_code": country_code.strip().upper(),
            "limit": limit,
        },
    )
    return [
        {
            "key": str(item.get("key", "")),
            "name": item.get("name", ""),
            "region": item.get("region", ""),
            "country_code": item.get("country_code", country_code.upper()),
        }
        for item in data.get("data", [])
    ]


def verify_ad_account(ad_account_id: str, access_token: Optional[str] = None) -> dict:
    """Verifica que el token de agencia de Virtuoso tenga acceso real a la cuenta del cliente."""
    acc = _resolve_ad_account_id(ad_account_id)
    try:
        data = _request_with_retry(
            "GET",
            f"{META_GRAPH_URL}/{acc}",
            access_token=access_token,
            params={"fields": "id,name,account_status,currency,timezone_name"},
        )
        return {
            "account_id": data.get("id", acc),
            "name": data.get("name"),
            "currency": data.get("currency"),
            "account_status": data.get("account_status"),
            "has_access": True,
        }
    except Exception as exc:
        logger.error("Sin acceso a cuenta Meta %s: %s", acc, exc)
        return {"account_id": acc, "has_access": False, "error": str(exc)}


def create_campaign(
    config: CampaignConfig,
    ad_account_id: Optional[str] = None,
    access_token: Optional[str] = None,
) -> str:
    """Crea una campaña en Meta Ads en estado PAUSED (protección de presupuesto)."""
    acc = _resolve_ad_account_id(ad_account_id)
    bid_strategy = config.bid_strategy
    # Meta rechaza LOWEST_COST_WITH_BID_CAP si no hay bid_cap_cents definido
    if bid_strategy == "LOWEST_COST_WITH_BID_CAP" and not config.bid_cap_cents:
        bid_strategy = "LOWEST_COST_WITHOUT_CAP"

    payload = {
        "name": config.name,
        "objective": config.objective,
        "status": "PAUSED",
        "special_ad_categories": config.special_ad_categories,
        "daily_budget": config.budget_daily_cents,
        "bid_strategy": bid_strategy,
    }

    response = _request_with_retry(
        "POST",
        f"{META_GRAPH_URL}/{acc}/campaigns",
        access_token=access_token,
        json_payload=payload,
    )
    campaign_id = response["id"]
    logger.info("Campaña Meta creada [%s]: %s (ID: %s)", acc, config.name, campaign_id)
    return campaign_id


def create_ad_set(
    config: AdSetConfig,
    ad_account_id: Optional[str] = None,
    access_token: Optional[str] = None,
) -> str:
    """Crea un Ad Set respetando país, ciudades y restricciones de Special Ad Categories."""
    acc = _resolve_ad_account_id(ad_account_id)

    # Prioridad geográfica: 1) Colonias/Pines exactos (custom_locations), 2) Ciudades, 3) Países (Nacional/Internacional)
    if config.target_custom_locations:
        normalized_pins = []
        for pin in config.target_custom_locations:
            normalized_pins.append(
                {
                    "latitude": float(pin["latitude"]),
                    "longitude": float(pin["longitude"]),
                    "radius": max(1, min(80, int(pin.get("radius", 5)))),
                    "distance_unit": pin.get("distance_unit", "kilometer"),
                    **({"name": str(pin["name"])[:100]} if pin.get("name") else {}),
                }
            )
        geo_locations: dict = {"custom_locations": normalized_pins}
    elif config.target_geo_cities:
        normalized_cities = []
        for city in config.target_geo_cities:
            c = dict(city)
            unit = c.get("distance_unit", "kilometer")
            if "radius" in c:
                min_r = 17 if unit == "kilometer" else 10
                c["radius"] = max(min_r, int(c["radius"]))
            normalized_cities.append(c)
        geo_locations = {"cities": normalized_cities}
    elif config.target_geo_countries:
        geo_locations = {"countries": [c.strip().upper() for c in config.target_geo_countries if c.strip()]}
    else:
        geo_locations = {"countries": [config.target_geo_country.upper()]}

    # Si aplica categoría especial (ej. HOUSING), Meta prohíbe restringir edad/género
    is_special = bool(config.special_ad_categories)
    targeting: dict = {
        "age_min": 18 if is_special else config.age_min,
        "age_max": 65 if is_special else config.age_max,
        "geo_locations": geo_locations,
        "targeting_automation": {"advantage_audience": 0},
    }
    if not is_special and config.genders and config.genders != [1, 2]:
        targeting["genders"] = config.genders
    if config.interests and not is_special:
        targeting["flexible_spec"] = [{"interests": config.interests}]

    payload: dict = {
        "name": config.name,
        "campaign_id": config.campaign_id,
        "billing_event": config.billing_event,
        "optimization_goal": config.optimization_goal,
        "targeting": targeting,
        "status": "PAUSED",
    }
    if config.destination_type:
        payload["destination_type"] = config.destination_type
    if config.promoted_object:
        payload["promoted_object"] = config.promoted_object
    if config.daily_budget_cents:
        payload["daily_budget"] = config.daily_budget_cents
    if config.bid_cap_cents:
        payload["bid_amount"] = config.bid_cap_cents

    response = _request_with_retry(
        "POST",
        f"{META_GRAPH_URL}/{acc}/adsets",
        access_token=access_token,
        json_payload=payload,
    )
    ad_set_id = response["id"]
    logger.info("Ad Set Meta creado: %s (ID: %s)", config.name, ad_set_id)
    return ad_set_id


def upload_image_from_b64(
    image_b64: str,
    ad_account_id: Optional[str] = None,
    access_token: Optional[str] = None,
) -> str:
    """Sube una imagen en base64 a la biblioteca de Meta Ads y retorna su hash."""
    acc = _resolve_ad_account_id(ad_account_id)
    response = _request_with_retry(
        "POST",
        f"{META_GRAPH_URL}/{acc}/adimages",
        access_token=access_token,
        data_payload={"bytes": image_b64},
    )
    images_data = response.get("images", {})
    if not images_data:
        raise RuntimeError("Meta no devolvió hash para la imagen subida.")
    image_hash = next(iter(images_data.values()))["hash"]
    logger.info("Imagen subida a Meta [%s]. Hash: %s", acc, image_hash)
    return image_hash


def create_ad_creative(
    config: AdCreativeConfig,
    ad_account_id: Optional[str] = None,
    access_token: Optional[str] = None,
) -> str:
    """Crea el creativo del anuncio (soporta Link estándar y Click-to-WhatsApp)."""
    acc = _resolve_ad_account_id(ad_account_id)
    image_hash = config.image_hash
    if not image_hash and config.image_b64:
        image_hash = upload_image_from_b64(config.image_b64, ad_account_id=acc, access_token=access_token)

    if config.is_whatsapp or config.call_to_action == "WHATSAPP_MESSAGE":
        cta = {
            "type": "WHATSAPP_MESSAGE",
            "value": {"app_destination": "WHATSAPP"},
        }
        link_url = "https://api.whatsapp.com/send"
    else:
        cta = {
            "type": config.call_to_action,
            "value": {"link": config.destination_url},
        }
        link_url = config.destination_url

    link_data: dict = {
        "message": config.body_text,
        "name": config.headline,
        "link": link_url,
        "call_to_action": cta,
    }
    if image_hash:
        link_data["image_hash"] = image_hash
    elif config.image_url:
        link_data["picture"] = config.image_url

    object_story_spec: dict = {
        "page_id": config.page_id,
        "link_data": link_data,
    }
    if config.instagram_user_id:
        object_story_spec["instagram_user_id"] = config.instagram_user_id

    payload = {
        "name": config.name,
        "object_story_spec": object_story_spec,
    }
    response = _request_with_retry(
        "POST",
        f"{META_GRAPH_URL}/{acc}/adcreatives",
        access_token=access_token,
        json_payload=payload,
    )
    creative_id = response["id"]
    logger.info("Creativo Meta creado: %s (ID: %s)", config.name, creative_id)
    return creative_id


def create_ad(
    name: str,
    ad_set_id: str,
    creative_id: str,
    ad_account_id: Optional[str] = None,
    status: str = "PAUSED",
    access_token: Optional[str] = None,
) -> str:
    """Crea el Ad final que conecta el Ad Set con el Ad Creative."""
    acc = _resolve_ad_account_id(ad_account_id)
    payload = {
        "name": name,
        "adset_id": ad_set_id,
        "creative": {"creative_id": creative_id},
        "status": status,
    }
    response = _request_with_retry(
        "POST",
        f"{META_GRAPH_URL}/{acc}/ads",
        access_token=access_token,
        json_payload=payload,
    )
    ad_id = response["id"]
    logger.info("Anuncio Meta creado: %s (ID: %s)", name, ad_id)
    return ad_id


def update_campaign_status(
    campaign_id: str,
    status: str,
    access_token: Optional[str] = None,
) -> dict:
    """Activa o pausa una campaña en Meta Ads ('ACTIVE' | 'PAUSED')."""
    normalized = status.strip().upper()
    if normalized not in {"ACTIVE", "PAUSED"}:
        raise ValueError("Estado permitido en Meta: 'ACTIVE' o 'PAUSED'.")
    return _request_with_retry(
        "POST",
        f"{META_GRAPH_URL}/{campaign_id}",
        access_token=access_token,
        json_payload={"status": normalized},
    )


def swap_ad_creative(
    ad_id: str,
    new_creative_id: str,
    access_token: Optional[str] = None,
) -> dict:
    """Reemplaza el creativo de un anuncio existente (Creative Swap autónomo)."""
    return _request_with_retry(
        "POST",
        f"{META_GRAPH_URL}/{ad_id}",
        access_token=access_token,
        json_payload={"creative": {"creative_id": new_creative_id}},
    )


def get_campaign_insights(
    campaign_id: str,
    date_preset: str = "last_7d",
    access_token: Optional[str] = None,
) -> dict:
    """
    Obtiene y normaliza métricas de rendimiento de una campaña en Meta Ads.
    Retorna spend_usd, ctr, cpc_usd, frequency, impressions, clicks, leads, cpl_usd y roas.
    """
    data = _request_with_retry(
        "GET",
        f"{META_GRAPH_URL}/{campaign_id}/insights",
        access_token=access_token,
        params={
            "date_preset": date_preset,
            "fields": "spend,ctr,cpc,cpm,frequency,impressions,clicks,actions,purchase_roas",
        },
    )
    rows = data.get("data") or []
    if not rows:
        return {}

    m = rows[0]
    spend = float(m.get("spend", 0) or 0)
    impressions = int(m.get("impressions", 0) or 0)
    clicks = int(m.get("clicks", 0) or 0)
    ctr = float(m.get("ctr", 0) or 0)
    cpc = float(m.get("cpc", 0) or 0)
    frequency = float(m.get("frequency", 0) or 0)

    # Extraer leads de Meta actions (lead, onsite_conversion.lead_grouped, messaging_conversation_started_7d)
    leads = 0
    lead_action_types = {
        "lead",
        "onsite_conversion.lead_grouped",
        "offsite_conversion.fb_pixel_lead",
        "onsite_conversion.messaging_conversation_started_7d",
    }
    for action in m.get("actions") or []:
        if action.get("action_type") in lead_action_types:
            leads += int(float(action.get("value", 0) or 0))

    # Extraer ROAS de compra si existe
    roas = 0.0
    purchase_roas = m.get("purchase_roas") or []
    if isinstance(purchase_roas, list) and purchase_roas:
        roas = float(purchase_roas[0].get("value", 0) or 0)

    cpl = round(spend / leads, 2) if leads > 0 else None

    return {
        "spend_usd": round(spend, 2),
        "impressions": impressions,
        "clicks": clicks,
        "ctr": round(ctr, 2),
        "cpc_usd": round(cpc, 2),
        "frequency": round(frequency, 2),
        "leads": leads,
        "cpl_usd": cpl,
        "roas": round(roas, 2),
        "raw": m,
    }
