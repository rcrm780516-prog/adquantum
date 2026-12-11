"""
main.py — AdQuantum Backend API v3.1.0 (Virtuoso Growth Marketing — Meta Ads Edition)
Motor Autónomo 100% enfocado en Meta Ads (Facebook, Instagram, Reels, Stories y Leads/WhatsApp):
Estrategia IA con RAG real, Cumplimiento COFEPRIS/Meta, Simulador KPI, Generación Creativa
(Gemini Nano Banana 2.1), Trading Multi-Cliente Thread-Safe y Optimización RL.

Ejecutar:
    uvicorn main:app --reload --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

import base64
import json
import logging
import os
import uuid
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from typing import Optional
from urllib.parse import urlencode

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from PIL import Image
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from modules.config import (
    NICHE_BENCHMARKS,
    get_environment,
    get_niche_benchmark,
    is_development,
    normalize_niche,
    verify_admin_key,
)
from modules.database import (
    AdAccount,
    Campaign,
    Client,
    CreativeAsset,
    OptimizationLog,
    SocialPost,
    SwapProposal,
    create_tables,
    get_client_ad_account,
    get_db,
    utcnow,
)

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("adquantum.api")

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
MAX_REFERENCE_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB
STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 AdQuantum API v3.4.0 (Meta Ads · Virtuoso Growth Marketing) iniciando...")
    create_tables()
    _bootstrap_admin_if_configured()
    try:
        from modules.vector_db import seed_database

        seed_database()
    except Exception as exc:
        logger.warning("Inicialización de Vector DB con advertencia: %s", exc)
    logger.info("✅ AdQuantum v3.4.0 listo.")
    yield
    logger.info("👋 AdQuantum cerrándose.")


def _bootstrap_admin_if_configured() -> None:
    """Si VIRTUOSO_ADMIN_EMAIL y VIRTUOSO_ADMIN_PASSWORD están en .env, crea o asegura el admin."""
    admin_email = os.getenv("VIRTUOSO_ADMIN_EMAIL", "").strip().lower()
    admin_password = os.getenv("VIRTUOSO_ADMIN_PASSWORD", "").strip()
    if not admin_email or len(admin_password) < 8:
        return
    from modules.auth.password_auth import hash_password
    from modules.database import SessionLocal, get_client_by_email

    db = SessionLocal()
    try:
        existing = get_client_by_email(db, admin_email)
        if not existing:
            db.add(
                Client(
                    id=str(uuid.uuid4()),
                    email=admin_email,
                    name=os.getenv("VIRTUOSO_ADMIN_NAME", "Virtuoso Admin"),
                    password_hash=hash_password(admin_password),
                    role="ADMIN",
                    niche="general",
                    business_name="Virtuoso Growth Marketing",
                    city="Guadalajara",
                    country="MX",
                    created_at=utcnow(),
                )
            )
            db.commit()
            logger.info("Cuenta ADMIN inicial creada para %s", admin_email)
        elif existing.role != "ADMIN":
            existing.role = "ADMIN"
            db.commit()
    finally:
        db.close()


app = FastAPI(
    title="AdQuantum API — Meta Ads Autonomous Engine (Virtuoso Growth Marketing)",
    description=(
        "Motor Autónomo 100% Meta Ads: Estrategia IA con RAG Vector DB, Cumplimiento COFEPRIS/Meta, "
        "Simulador Financiero KPI, Generación Creativa Dual (ChatGPT + Gemini) y Optimización RL."
    ),
    version="3.4.0",
    lifespan=lifespan,
)

if is_development():
    allowed_origins = list(
        {
            FRONTEND_URL,
            "http://localhost:3000",
            "http://localhost:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        }
    )
else:
    # Sección 5.3: en producción, CORS cerrado exclusivamente a FRONTEND_URL
    allowed_origins = [FRONTEND_URL] if FRONTEND_URL else []

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Dependencias de seguridad
# ---------------------------------------------------------------------------

def get_current_client(request: Request, db: Session = Depends(get_db)) -> Client:
    from modules.auth.google_auth import verify_session_token

    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token de sesión requerido.")
    token = auth[len("Bearer "):].strip()
    payload = verify_session_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Token inválido o expirado.")

    client = db.query(Client).filter(Client.id == payload["sub"]).first()
    if not client or not client.is_active:
        raise HTTPException(status_code=401, detail="Cliente no encontrado o inactivo.")
    return client


def require_admin(x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key")) -> None:
    if not verify_admin_key(x_admin_key):
        raise HTTPException(status_code=403, detail="Acceso administrativo denegado.")


def _serialize_client_profile(client: Client, db: Session) -> dict:
    accounts = db.query(AdAccount).filter(AdAccount.client_id == client.id).all()
    return {
        "id": client.id,
        "name": client.name,
        "email": client.email,
        "role": client.role or "CLIENT",
        "picture": client.picture_url,
        "niche": client.niche,
        "business_name": client.business_name,
        "city": client.city,
        "country": client.country,
        "whatsapp_number": client.whatsapp_number,
        "meta_page_id": client.meta_page_id,
        "meta_instagram_id": client.meta_instagram_id,
        "avg_ticket_usd": client.avg_ticket_usd,
        "target_cpl_usd": client.target_cpl_usd,
        "ad_accounts": [
            {
                "id": a.id,
                "platform": a.platform,
                "account_id": a.account_id,
                "account_name": a.account_name,
                "currency": a.currency,
                "is_verified": a.is_verified,
            }
            for a in accounts
        ],
        "created_at": client.created_at.isoformat() if client.created_at else None,
    }


def _has_admin_access(request: Request, x_admin_key: Optional[str], db: Session) -> bool:
    if is_development() or verify_admin_key(x_admin_key):
        return True
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        from modules.auth.google_auth import verify_session_token

        payload = verify_session_token(auth[len("Bearer "):].strip())
        if payload:
            cl = db.query(Client).filter(Client.id == payload["sub"]).first()
            if cl and cl.is_active and (cl.role or "").upper() == "ADMIN":
                return True
    return False


# ---------------------------------------------------------------------------
# HEALTH, META DIAGNOSTICS & COMMAND CENTER UI
# ---------------------------------------------------------------------------

@app.get("/", tags=["health"])
def root(request: Request):
    # Si un usuario abre el dominio desde navegador web, redirigir directo a la app /app
    accept = request.headers.get("accept", "")
    if "text/html" in accept and "application/json" not in accept:
        return RedirectResponse(url="/app")
    return {
        "service": "AdQuantum API — Meta Ads Engine (Virtuoso Growth Marketing)",
        "version": "3.4.0",
        "platform_focus": "META_ADS",
        "environment": get_environment(),
        "status": "online",
        "dashboard": "/app",
        "docs": "/docs",
    }


@app.get("/health", tags=["health"])
def health_check():
    from modules.vector_db import get_vector_backend_status

    return {
        "status": "healthy",
        "version": "3.4.0",
        "platform_focus": "META_ADS",
        "environment": get_environment(),
        "vector_db": get_vector_backend_status(),
        "integrations": {
            "openai_configured": bool(os.getenv("OPENAI_API_KEY")),
            "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
            "claude_configured": bool(os.getenv("ANTHROPIC_API_KEY")),
            "meta_configured": bool(os.getenv("VIRTUOSO_META_SYSTEM_TOKEN") or os.getenv("META_ACCESS_TOKEN")),
            "google_oauth_configured": bool(os.getenv("GOOGLE_CLIENT_ID") and os.getenv("GOOGLE_CLIENT_SECRET")),
        },
    }


@app.get("/api/meta/status", tags=["meta"])
def meta_connection_status(
    request: Request,
    x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key"),
    db: Session = Depends(get_db),
):
    """
    Diagnostica en vivo el token de Meta Ads, sus permisos (ads_management, ads_read)
    y lista las cuentas publicitarias y páginas de Facebook accesibles.
    """
    if not _has_admin_access(request, x_admin_key, db):
        raise HTTPException(status_code=403, detail="Se requiere acceso ADMIN o X-Admin-Key válida.")

    from modules.meta_trader import check_meta_connection

    try:
        return check_meta_connection()
    except EnvironmentError as exc:
        return {"connected": False, "ready_to_launch": False, "error": str(exc)}
    except Exception as exc:
        logger.exception("Error diagnosticando Meta Ads: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/meta/cities", tags=["meta"])
def search_meta_cities_endpoint(
    q: str,
    country: str = "MX",
    client: Client = Depends(get_current_client),
):
    """Busca claves oficiales de ciudades en Meta Ads para segmentación local exacta."""
    from modules.meta_trader import search_meta_cities

    try:
        return {"cities": search_meta_cities(query=q, country_code=country)}
    except Exception as exc:
        logger.warning("Error buscando ciudades Meta (%s): %s", q, exc)
        return {"cities": [], "error": str(exc)}


@app.get("/api/geo/search", tags=["meta"])
def search_geo_locations_endpoint(
    q: str,
    country: Optional[str] = None,
    client: Client = Depends(get_current_client),
):
    """
    Geocodificador unificado para el mapa interactivo de Ads Quantum:
    busca países, ciudades y colonias/barrios con latitud/longitud exacta (OpenStreetMap Nominatim)
    y enriquece ciudades con su Meta City Key cuando aplica.
    """
    import requests as _req

    query = (q or "").strip()
    if len(query) < 2:
        return {"locations": []}

    params: dict = {
        "q": query,
        "format": "json",
        "addressdetails": 1,
        "limit": 6,
        "accept-language": "es",
    }
    if country and len(country.strip()) == 2:
        params["countrycodes"] = country.strip().lower()

    results: list[dict] = []
    try:
        resp = _req.get(
            "https://nominatim.openstreetmap.org/search",
            params=params,
            headers={"User-Agent": "AdsQuantum-Virtuoso/3.4 (+https://virtuosomkt.com)"},
            timeout=10,
        )
        if resp.status_code == 200:
            for item in resp.json():
                addr = item.get("address") or {}
                cc = str(addr.get("country_code") or country or "MX").upper()
                addresstype = str(item.get("addresstype") or item.get("type") or "").lower()
                if addresstype in {"country"}:
                    kind = "country"
                elif addresstype in {"suburb", "neighbourhood", "quarter", "residential", "borough", "city_district", "postcode"}:
                    kind = "colonia"
                else:
                    kind = "city"

                short_name = (
                    addr.get("suburb")
                    or addr.get("neighbourhood")
                    or addr.get("city")
                    or addr.get("town")
                    or addr.get("municipality")
                    or addr.get("state")
                    or item.get("name")
                    or query
                )
                city_part = addr.get("city") or addr.get("town") or addr.get("municipality") or ""
                state_part = addr.get("state") or ""
                country_part = addr.get("country") or ""
                label_parts = [p for p in dict.fromkeys([short_name, city_part, state_part, country_part]) if p]
                results.append(
                    {
                        "id": f"geo_{item.get('place_id')}",
                        "name": short_name,
                        "label": ", ".join(label_parts[:3]) or item.get("display_name", query),
                        "kind": kind,
                        "country_code": cc,
                        "latitude": float(item["lat"]),
                        "longitude": float(item["lon"]),
                        "default_radius_km": 5 if kind == "colonia" else 20,
                        "city_key": None,
                    }
                )
    except Exception as exc:
        logger.warning("Error consultando Nominatim para '%s': %s", query, exc)

    # Enriquecer primer resultado tipo ciudad con city_key oficial de Meta si está disponible
    if results and results[0]["kind"] == "city":
        try:
            from modules.meta_trader import search_meta_cities

            meta_matches = search_meta_cities(query=results[0]["name"], country_code=results[0]["country_code"], limit=2)
            if meta_matches:
                results[0]["city_key"] = meta_matches[0]["key"]
        except Exception:
            pass

    return {"locations": results}


@app.get("/app", include_in_schema=False)
def command_center_ui():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Command Center UI no encontrado.")
    return FileResponse(index_path)


# ---------------------------------------------------------------------------
# AUTH (Google OAuth + CSRF State + Dev Login opcional)
# ---------------------------------------------------------------------------

@app.get("/auth/google", tags=["auth"])
def google_login():
    from modules.auth.google_auth import create_oauth_state, get_google_auth_url

    try:
        state = create_oauth_state()
        return RedirectResponse(get_google_auth_url(state=state))
    except EnvironmentError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


@app.get("/auth/google/callback", tags=["auth"])
async def google_callback(
    code: str,
    state: Optional[str] = None,
    db: Session = Depends(get_db),
):
    from modules.auth.google_auth import (
        create_session_token,
        exchange_code_for_token,
        get_google_user_info,
        upsert_client_from_google,
        verify_oauth_state,
    )

    if not verify_oauth_state(state):
        raise HTTPException(status_code=400, detail="Estado OAuth (CSRF) inválido o expirado.")

    try:
        tokens = await exchange_code_for_token(code)
        user_info = await get_google_user_info(tokens["access_token"])
        client = upsert_client_from_google(db, user_info)
        session_token = create_session_token(client.id, client.email)
        query = urlencode({"token": session_token, "name": client.name})
        return RedirectResponse(f"{FRONTEND_URL}/dashboard?{query}")
    except Exception as exc:
        logger.exception("Error en Google callback: %s", exc)
        raise HTTPException(status_code=400, detail=str(exc))


class RegisterRequest(BaseModel):
    email: str
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=2, max_length=120)
    business_name: Optional[str] = None
    niche: str = "general"
    city: Optional[str] = None
    country: str = "MX"
    whatsapp_number: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


@app.post("/auth/register", tags=["auth"])
def register_client(req: RegisterRequest, db: Session = Depends(get_db)):
    """Registro real de nuevos clientes o estrategas con contraseña cifrada (scrypt)."""
    from modules.auth.google_auth import create_session_token
    from modules.auth.password_auth import hash_password
    from modules.database import get_client_by_email

    email = req.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Correo electrónico inválido.")

    if get_client_by_email(db, email):
        raise HTTPException(status_code=409, detail="Ya existe una cuenta registrada con ese correo.")

    canonical_niche = normalize_niche(req.niche)
    bm = get_niche_benchmark(canonical_niche)
    now = utcnow()
    # Si es la primera cuenta registrada en el sistema, otorgar rol ADMIN al propietario
    is_first_user = db.query(Client).count() == 0

    client = Client(
        id=str(uuid.uuid4()),
        email=email,
        name=req.name.strip(),
        password_hash=hash_password(req.password),
        role="ADMIN" if is_first_user else "CLIENT",
        niche=canonical_niche,
        business_name=(req.business_name or req.name).strip(),
        city=(req.city or "").strip() or None,
        country=req.country.strip().upper(),
        whatsapp_number=(req.whatsapp_number or "").strip() or None,
        avg_ticket_usd=bm.avg_ticket_usd,
        target_cpl_usd=bm.meta_cpl_usd,
        created_at=now,
        last_login=now,
    )
    db.add(client)
    db.commit()
    db.refresh(client)

    token = create_session_token(client.id, client.email)
    return {"token": token, "client": _serialize_client_profile(client, db)}


@app.post("/auth/login", tags=["auth"])
def login_client(req: LoginRequest, db: Session = Depends(get_db)):
    """Inicio de sesión real con correo y contraseña."""
    from modules.auth.google_auth import create_session_token
    from modules.auth.password_auth import verify_password
    from modules.database import get_client_by_email

    email = req.email.strip().lower()
    client = get_client_by_email(db, email)
    if not client or not client.is_active or not client.password_hash:
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos.")

    if not verify_password(req.password, client.password_hash):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos.")

    client.last_login = utcnow()
    db.commit()
    token = create_session_token(client.id, client.email)
    return {"token": token, "client": _serialize_client_profile(client, db)}


class DevLoginRequest(BaseModel):
    email: str = "dra.karla.verdugo@virtuoso.com.mx"
    name: str = "Dra. Karla Verdugo"
    niche: str = "traumatología"
    business_name: str = "Dra. Karla Verdugo · Traumatología y Ortopedia"
    city: str = "Mazatlán"
    country: str = "MX"


@app.post("/auth/dev-login", tags=["auth"])
def dev_login(req: DevLoginRequest, db: Session = Depends(get_db)):
    """Acceso rápido solo en ENVIRONMENT=development para operar localmente."""
    if not is_development():
        raise HTTPException(status_code=403, detail="dev-login solo está habilitado en desarrollo.")

    from modules.auth.google_auth import create_session_token
    from modules.database import get_client_by_email

    email = req.email.strip().lower()
    client = get_client_by_email(db, email)
    if not client:
        client = Client(
            id=str(uuid.uuid4()),
            email=email,
            name=req.name,
            niche=normalize_niche(req.niche),
            business_name=req.business_name,
            city=req.city,
            country=req.country,
            created_at=utcnow(),
            last_login=utcnow(),
        )
        db.add(client)
        db.commit()
        db.refresh(client)
    else:
        client.last_login = utcnow()
        db.commit()

    token = create_session_token(client.id, client.email)
    return {
        "token": token,
        "client": {
            "id": client.id,
            "email": client.email,
            "name": client.name,
            "niche": client.niche,
            "business_name": client.business_name,
        },
    }


@app.get("/auth/me", tags=["auth"])
def get_me(client: Client = Depends(get_current_client), db: Session = Depends(get_db)):
    return _serialize_client_profile(client, db)


# ---------------------------------------------------------------------------
# NICHES, COMPLIANCE & KPI FORECASTING (100% META ADS)
# ---------------------------------------------------------------------------

@app.get("/api/niches", tags=["intelligence"])
def list_niches():
    """Retorna todos los nichos soportados y sus benchmarks Meta Ads MX/LATAM."""
    return {
        "niches": [
            {
                "key": bm.key,
                "display_name": bm.display_name,
                "category": bm.category,
                "default_kpi_mode": bm.default_kpi_mode,
                "meta_cpl_usd": bm.meta_cpl_usd,
                "meta_ctr_pct": bm.meta_ctr_pct,
                "meta_cpm_usd": bm.meta_cpm_usd,
                "avg_ticket_usd": bm.avg_ticket_usd,
                "requires_cofepris": bm.requires_cofepris,
                "meta_special_category": bm.meta_special_category,
            }
            for bm in NICHE_BENCHMARKS.values()
        ]
    }


class ComplianceAuditRequest(BaseModel):
    niche: str = "general"
    country: str = "MX"
    ad_copies: list[str] = Field(default_factory=list)
    headlines: list[str] = Field(default_factory=list)
    image_prompts: list[str] = Field(default_factory=list)
    product_description: str = ""


@app.post("/api/compliance/audit", tags=["compliance"])
def compliance_audit_endpoint(req: ComplianceAuditRequest):
    """Audita copys, titulares y prompts contra COFEPRIS y políticas de Meta Ads."""
    from modules.compliance import audit_campaign_compliance

    report = audit_campaign_compliance(
        niche=req.niche,
        ad_copies=req.ad_copies,
        headlines=req.headlines,
        image_prompts=req.image_prompts,
        product_description=req.product_description,
        country=req.country,
    )
    return report.model_dump()


class ForecastRequest(BaseModel):
    niche: str = "general"
    budget_daily_usd: float = Field(gt=0)
    avg_ticket_usd: Optional[float] = Field(default=None, gt=0)
    close_rate: Optional[float] = Field(default=None, gt=0, le=1)
    days: int = Field(default=30, ge=7, le=365)


@app.post("/api/forecast/kpi", tags=["intelligence"])
def forecast_kpi_endpoint(req: ForecastRequest):
    """Simulador financiero 100% Meta Ads (Feed + Reels/Stories) a 30 días."""
    from modules.kpi_forecaster import forecast_campaign_kpis

    forecast = forecast_campaign_kpis(
        niche=req.niche,
        budget_daily_usd=req.budget_daily_usd,
        avg_ticket_usd=req.avg_ticket_usd,
        close_rate=req.close_rate,
        days=req.days,
    )
    return forecast.model_dump()


# ---------------------------------------------------------------------------
# ONBOARDING (META ADS)
# ---------------------------------------------------------------------------

class OnboardingRequest(BaseModel):
    niche: str
    business_name: str
    city: str
    country: str = "MX"
    whatsapp_number: Optional[str] = None
    meta_page_id: Optional[str] = None
    meta_instagram_id: Optional[str] = None
    avg_ticket_usd: Optional[float] = Field(default=None, gt=0)
    target_cpl_usd: Optional[float] = Field(default=None, gt=0)
    meta_ad_account_id: Optional[str] = None
    auto_verify_meta: bool = False


@app.post("/api/clients/onboarding", tags=["clients"])
def complete_onboarding(
    data: OnboardingRequest,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    canonical_niche = normalize_niche(data.niche)
    bm = get_niche_benchmark(canonical_niche)

    client.niche = canonical_niche
    client.business_name = data.business_name.strip()
    client.city = data.city.strip()
    client.country = data.country.strip().upper()
    if data.whatsapp_number is not None:
        client.whatsapp_number = data.whatsapp_number.strip() or None
    if data.meta_page_id is not None:
        client.meta_page_id = data.meta_page_id.strip() or None
    if data.meta_instagram_id is not None:
        client.meta_instagram_id = data.meta_instagram_id.strip() or None
    client.avg_ticket_usd = data.avg_ticket_usd or bm.avg_ticket_usd
    client.target_cpl_usd = data.target_cpl_usd or bm.meta_cpl_usd

    accounts = []

    if data.meta_ad_account_id:
        account_id = data.meta_ad_account_id.strip()
        if not account_id.startswith("act_"):
            account_id = f"act_{account_id}"

        verified_live = False
        detected_currency = "MXN"
        detected_name = f"Meta Ads — {client.business_name}"
        if data.auto_verify_meta:
            try:
                from modules.meta_trader import verify_ad_account

                check = verify_ad_account(account_id)
                if check.get("has_access"):
                    verified_live = True
                    detected_currency = check.get("currency") or "MXN"
                    detected_name = check.get("name") or detected_name
            except Exception as exc:
                logger.warning("Verificación live Meta omitida para %s: %s", account_id, exc)

        existing = (
            db.query(AdAccount)
            .filter(AdAccount.client_id == client.id, AdAccount.platform == "META")
            .first()
        )
        if existing:
            existing.account_id = account_id
            existing.account_name = detected_name
            existing.currency = detected_currency
            if verified_live:
                existing.is_verified = True
                existing.verified_at = utcnow()
        else:
            db.add(
                AdAccount(
                    id=str(uuid.uuid4()),
                    client_id=client.id,
                    platform="META",
                    account_id=account_id,
                    account_name=detected_name,
                    currency=detected_currency,
                    is_verified=verified_live,
                    verified_at=utcnow() if verified_live else None,
                )
            )
        accounts.append(
            {
                "platform": "META",
                "account_id": account_id,
                "currency": detected_currency,
                "is_verified": verified_live,
            }
        )

    db.commit()
    return {
        "message": "Perfil Meta Ads configurado correctamente.",
        "client_id": client.id,
        "niche": canonical_niche,
        "accounts": accounts,
        "profile": _serialize_client_profile(client, db),
    }


# ---------------------------------------------------------------------------
# BRIEF ESTRATÉGICO META ADS (RAG REAL + COMPLIANCE + FORECAST)
# ---------------------------------------------------------------------------

class BriefRequest(BaseModel):
    product_name: str
    description: str
    target_audience: str
    budget_daily_usd: float = Field(gt=0)
    geo: str
    niche: Optional[str] = None
    country: Optional[str] = None
    brand_colors: Optional[str] = None
    brand_style: Optional[str] = None
    avg_ticket_usd: Optional[float] = Field(default=None, gt=0)
    ai_provider: str = "auto"
    include_ads_library: bool = False


class AutoBriefRequest(BaseModel):
    prompt: str = Field(min_length=5, max_length=1200)
    budget_daily_usd: Optional[float] = Field(default=None, gt=0)
    geo: Optional[str] = None
    niche: Optional[str] = None
    country: Optional[str] = None
    include_ads_library: bool = True
    ai_provider: str = "auto"


class ResearchCompetitorsRequest(BaseModel):
    query: str = Field(min_length=2, max_length=200)
    niche: Optional[str] = None
    country: Optional[str] = None
    min_days_active: int = Field(default=14, ge=0, le=365)


def _attach_auto_targeting_city(strategy, geo: str, country: str, destination_hint: Optional[str] = None) -> None:
    from modules.brief_processor import resolve_auto_targeting_city

    resolved = resolve_auto_targeting_city(geo=geo, country=country)
    if resolved:
        strategy.meta_targeting_plan.city_key = resolved["city_key"]
        strategy.meta_targeting_plan.city_name = resolved["city_name"]
    strategy.meta_targeting_plan.country = country.upper()
    strategy.meta_targeting_plan.geo_radius_km = max(17, strategy.meta_targeting_plan.geo_radius_km)
    if destination_hint:
        strategy.meta_targeting_plan.destination_recommendation = destination_hint


@app.post("/api/brief/auto-generate", tags=["brief"])
def auto_generate_brief_endpoint(
    req: AutoBriefRequest,
    client: Client = Depends(get_current_client),
):
    """
    Flujo mágico de 1 sola frase:
    1) Convierte la idea del usuario en un Brief completo.
    2) Espía Meta Ads Library en vivo para detectar anuncios ganadores similares.
    3) Genera estrategia Meta Ads + segmentación automática (ciudad Meta real + edades + intereses).
    """
    from modules.brief_processor import BriefInput, generate_auto_brief_from_prompt, process_brief
    from modules.scraper import research_competitor_ads
    from modules.vector_db import search_winning_pattern

    effective_country = (req.country or client.country or "MX").upper()
    city_hint = (req.geo or client.city or "").strip() or None
    niche_hint = req.niche or client.niche

    try:
        draft = generate_auto_brief_from_prompt(
            prompt_text=req.prompt,
            niche_hint=niche_hint,
            city_hint=city_hint,
            country=effective_country,
            budget_daily_usd=req.budget_daily_usd,
            ai_provider=req.ai_provider,
        )
        effective_niche = normalize_niche(draft.niche)

        competitor_ads: list[dict] = []
        ads_library_source = "disabled"
        ads_library_indexed = 0
        ads_library_url = None
        if req.include_ads_library:
            research = research_competitor_ads(
                keywords=draft.search_keywords or [draft.product_name],
                niche=effective_niche,
                country=draft.country,
                min_days_active=14,
                max_results=5,
                index_to_vectordb=True,
            )
            competitor_ads = research.get("competitor_ads", [])
            ads_library_source = research.get("source", "vector_db_benchmark")
            ads_library_indexed = research.get("indexed_count", 0)
            ads_library_url = research.get("ads_library_url")

        patterns = search_winning_pattern(
            f"{draft.product_name} {draft.description} {draft.target_audience}",
            niche=effective_niche,
            top_k=3,
        )

        brief_input = BriefInput(
            product_name=draft.product_name,
            description=draft.description,
            target_audience=draft.target_audience,
            budget_daily_usd=draft.budget_daily_usd,
            geo=draft.geo,
            niche=effective_niche,
            country=draft.country,
            brand_colors=draft.brand_colors,
            brand_style=draft.brand_style,
            avg_ticket_usd=client.avg_ticket_usd,
            ai_provider=req.ai_provider,
        )
        strategy = process_brief(
            brief_input,
            matched_patterns=patterns,
            competitor_ads=competitor_ads,
        )
        _attach_auto_targeting_city(
            strategy,
            geo=draft.geo,
            country=draft.country,
            destination_hint=draft.destination_recommendation,
        )

        return {
            "client_id": client.id,
            "niche": effective_niche,
            "generated_brief": draft.model_dump(),
            "strategy": strategy.model_dump(),
            "competitor_ads": competitor_ads,
            "ads_library_source": ads_library_source,
            "ads_library_indexed": ads_library_indexed,
            "ads_library_url": ads_library_url,
            "vector_db_matches": [
                {
                    "pattern_id": r.pattern.id,
                    "niche": r.pattern.niche,
                    "platform": r.pattern.platform,
                    "format": r.pattern.format,
                    "days_running": r.pattern.days_running,
                    "visual_style": r.pattern.visual_style,
                    "ctr_score": r.pattern.ctr_score,
                    "similarity": round(r.similarity_score, 3),
                }
                for r in patterns
            ],
        }
    except Exception as exc:
        logger.exception("Error en auto-generate brief: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/intelligence/research", tags=["intelligence"])
def research_competitors_endpoint(
    req: ResearchCompetitorsRequest,
    client: Client = Depends(get_current_client),
):
    """Espía anuncios ganadores activos en Meta Ads Library para el tema/nicho solicitado."""
    from modules.scraper import research_competitor_ads

    effective_niche = normalize_niche(req.niche or client.niche)
    effective_country = (req.country or client.country or "MX").upper()
    keywords = [k.strip() for k in req.query.split(",") if k.strip()] or [req.query.strip()]

    try:
        return research_competitor_ads(
            keywords=keywords,
            niche=effective_niche,
            country=effective_country,
            min_days_active=req.min_days_active,
            max_results=6,
            index_to_vectordb=True,
        )
    except Exception as exc:
        logger.exception("Error investigando competidores en Meta Ads Library: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/brief/process", tags=["brief"])
def process_brief_endpoint(
    brief: BriefRequest,
    client: Client = Depends(get_current_client),
):
    from modules.brief_processor import BriefInput, process_brief
    from modules.scraper import research_competitor_ads
    from modules.vector_db import search_winning_pattern

    effective_niche = normalize_niche(brief.niche or client.niche)
    effective_country = (brief.country or client.country or "MX").upper()

    try:
        competitor_ads: list[dict] = []
        ads_library_source = "disabled"
        if brief.include_ads_library:
            research = research_competitor_ads(
                keywords=[brief.product_name, effective_niche],
                niche=effective_niche,
                country=effective_country,
                min_days_active=14,
                max_results=5,
                index_to_vectordb=True,
            )
            competitor_ads = research.get("competitor_ads", [])
            ads_library_source = research.get("source", "vector_db_benchmark")

        patterns = search_winning_pattern(
            f"{brief.product_name} {brief.description} {brief.target_audience}",
            niche=effective_niche,
            top_k=3,
        )
        strategy = process_brief(
            BriefInput(
                product_name=brief.product_name,
                description=brief.description,
                target_audience=brief.target_audience,
                budget_daily_usd=brief.budget_daily_usd,
                geo=brief.geo,
                niche=effective_niche,
                country=effective_country,
                brand_colors=brief.brand_colors,
                brand_style=brief.brand_style,
                avg_ticket_usd=brief.avg_ticket_usd or client.avg_ticket_usd,
                ai_provider=brief.ai_provider,
            ),
            matched_patterns=patterns,
            competitor_ads=competitor_ads,
        )
        _attach_auto_targeting_city(strategy, geo=brief.geo, country=effective_country)

        return {
            "client_id": client.id,
            "niche": effective_niche,
            "strategy": strategy.model_dump(),
            "competitor_ads": competitor_ads,
            "ads_library_source": ads_library_source,
            "vector_db_matches": [
                {
                    "pattern_id": r.pattern.id,
                    "niche": r.pattern.niche,
                    "platform": r.pattern.platform,
                    "format": r.pattern.format,
                    "days_running": r.pattern.days_running,
                    "visual_style": r.pattern.visual_style,
                    "ctr_score": r.pattern.ctr_score,
                    "similarity": round(r.similarity_score, 3),
                }
                for r in patterns
            ],
        }
    except Exception as exc:
        logger.exception("Error procesando brief Meta Ads: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# CREATIVES (Gemini Nano Banana 2.1 Multi-Aspect + Referencias Validadas)
# ---------------------------------------------------------------------------

class GenerateImagesRequest(BaseModel):
    image_prompts: list[str] = Field(min_length=1, max_length=10)
    reference_image_b64: Optional[str] = None
    reference_images_b64: Optional[list[str]] = None
    aspect_ratios: list[str] = Field(default_factory=lambda: ["1:1", "4:5", "9:16"])
    image_size: str = "1K"
    provider: str = "auto"  # "auto" | "openai" | "gemini"
    niche: Optional[str] = None
    campaign_id: Optional[str] = None


@app.post("/api/creatives/generate", tags=["creatives"])
def generate_creatives_endpoint(
    req: GenerateImagesRequest,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    from modules.creative_gen import enhance_prompt_for_niche, generate_campaign_creatives

    effective_niche = normalize_niche(req.niche or client.niche)
    try:
        enriched = [enhance_prompt_for_niche(p, effective_niche) for p in req.image_prompts]
        results = generate_campaign_creatives(
            image_prompts=enriched,
            reference_image_b64=req.reference_image_b64,
            reference_images_b64=req.reference_images_b64,
            aspect_ratios=req.aspect_ratios,
            image_size=req.image_size,
            provider=req.provider,
        )

        for item in results:
            if item["status"] == "success":
                asset = CreativeAsset(
                    id=str(uuid.uuid4()),
                    client_id=client.id,
                    campaign_id=req.campaign_id,
                    niche=effective_niche,
                    prompt=item["prompt"],
                    aspect_ratio=item["aspect_ratio"],
                    model_used=item.get("model"),
                    status="READY",
                )
                db.add(asset)
                item["asset_id"] = asset.id
        db.commit()

        return {
            "generated": sum(1 for r in results if r["status"] == "success"),
            "total": len(req.image_prompts),
            "niche": effective_niche,
            "creatives": results,
        }
    except Exception as exc:
        logger.exception("Error generando creativos: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/creatives/upload-reference", tags=["creatives"])
async def upload_reference(
    file: UploadFile = File(...),
    client: Client = Depends(get_current_client),
):
    contents = await file.read(MAX_REFERENCE_IMAGE_BYTES + 1)
    if len(contents) > MAX_REFERENCE_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Imagen demasiado grande. Máximo permitido: {MAX_REFERENCE_IMAGE_BYTES // (1024 * 1024)} MB.",
        )

    try:
        with Image.open(BytesIO(contents)) as img:
            img.verify()
            fmt = (img.format or "").upper()
            width, height = img.size
        if fmt not in {"JPEG", "PNG", "WEBP"}:
            raise HTTPException(status_code=400, detail=f"Formato no soportado ({fmt}). Usa JPEG, PNG o WEBP.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="El archivo subido no es una imagen válida.")

    return {
        "filename": file.filename,
        "format": fmt,
        "width": width,
        "height": height,
        "image_b64": base64.b64encode(contents).decode("utf-8"),
        "size_kb": round(len(contents) / 1024, 1),
    }


# ---------------------------------------------------------------------------
# CAMPAIGNS (100% META ADS: Launch Thread-Safe + Metrics + RL + Creative Swap)
# ---------------------------------------------------------------------------

class LaunchMetaRequest(BaseModel):
    name: str
    budget_daily_usd: float = Field(gt=0)            # En la moneda de la cuenta Meta (ej. 50 MXN o 20 USD)
    headline: str
    body_text: str
    destination_url: str = "https://api.whatsapp.com/send"
    destination_type: Optional[str] = None           # "WHATSAPP" | "WEBSITE" | auto-detectado por URL
    campaign_goal: Optional[str] = None              # "WHATSAPP" | "LEADS" | "ENGAGEMENT" | "AWARENESS" | "REACH" | "TRAFFIC" | "SALES"
    whatsapp_phone_number: Optional[str] = None
    page_id: Optional[str] = None
    instagram_user_id: Optional[str] = None
    geo_scope: str = "LOCAL"                         # "LOCAL" | "NATIONAL" | "INTERNATIONAL"
    countries: list[str] = Field(default_factory=list)
    custom_locations: list[dict] = Field(default_factory=list)  # [{latitude, longitude, radius, name}]
    city_key: Optional[str] = None                   # e.g. "1535012" (Mazatlán)
    city_radius_km: int = Field(default=20, ge=17, le=80)
    age_min: int = Field(default=25, ge=18, le=65)
    age_max: int = Field(default=65, ge=18, le=65)
    genders: list[int] = Field(default_factory=lambda: [1, 2])
    call_to_action: Optional[str] = None
    objective: Optional[str] = None
    optimization_goal: Optional[str] = None
    kpi_mode: str = "LEAD_GEN"
    target_cpl_usd: Optional[float] = None
    target_roas: Optional[float] = None
    bid_cap_usd: Optional[float] = None
    special_ad_categories: list[str] = Field(default_factory=list)
    image_b64: Optional[str] = None
    image_url: Optional[str] = None
    image_prompt_used: Optional[str] = None
    ad_copy_used: Optional[str] = None
    db_pattern_reference: Optional[str] = None
    ai_confidence_score: Optional[float] = None
    force_override_compliance: bool = False


@app.post("/api/campaigns/meta/launch", tags=["campaigns"])
def launch_meta(
    req: LaunchMetaRequest,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    from modules.compliance import audit_campaign_compliance
    from modules.meta_trader import (
        AdCreativeConfig,
        AdSetConfig,
        CampaignConfig,
        create_ad,
        create_ad_creative,
        create_ad_set,
        create_campaign,
    )

    account = get_client_ad_account(db, client.id, "META", require_verified=True)
    if not account:
        unverified = get_client_ad_account(db, client.id, "META", require_verified=False)
        if unverified:
            raise HTTPException(
                status_code=403,
                detail="Tu cuenta Meta Ads está registrada pero pendiente de verificación por Virtuoso.",
            )
        raise HTTPException(status_code=400, detail="Cuenta Meta no configurada. Completa el onboarding.")

    resolved_page_id = (req.page_id or client.meta_page_id or "").strip()
    if not resolved_page_id:
        raise HTTPException(status_code=400, detail="Se requiere el ID de Página de Facebook (page_id).")

    compliance = audit_campaign_compliance(
        niche=client.niche,
        ad_copies=[req.body_text],
        headlines=[req.headline],
        image_prompts=[req.image_prompt_used] if req.image_prompt_used else [],
        product_description=req.name,
        country=client.country or "MX",
    )
    if compliance.status == "BLOCKED" and not req.force_override_compliance:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "Campaña bloqueada preventivamente por alto riesgo de rechazo en Meta/COFEPRIS.",
                "compliance": compliance.model_dump(),
            },
        )

    special_cats = sorted(set(req.special_ad_categories).union(compliance.special_ad_categories))
    bid_cap_cents = int(req.bid_cap_usd * 100) if req.bid_cap_usd else None
    country = (client.country or "MX").upper()
    bm = get_niche_benchmark(client.niche)

    dest_url_lower = (req.destination_url or "").lower()
    goal_key = (req.campaign_goal or "").strip().upper()
    if req.destination_type:
        is_whatsapp = req.destination_type.strip().upper() == "WHATSAPP"
    elif goal_key in {"WHATSAPP", "ENGAGEMENT"}:
        is_whatsapp = True
    elif goal_key in {"AWARENESS", "REACH", "TRAFFIC", "SALES"}:
        is_whatsapp = False
    else:
        is_whatsapp = ("whatsapp.com" in dest_url_lower) or ("wa.me/" in dest_url_lower)

    goal_map = {
        "WHATSAPP": ("OUTCOME_ENGAGEMENT", "CONVERSATIONS", "WHATSAPP_MESSAGE"),
        "ENGAGEMENT": ("OUTCOME_ENGAGEMENT", "CONVERSATIONS" if is_whatsapp else "POST_ENGAGEMENT", "WHATSAPP_MESSAGE" if is_whatsapp else "LEARN_MORE"),
        "LEADS": ("OUTCOME_LEADS", "LEAD_GENERATION", "LEARN_MORE"),
        "AWARENESS": ("OUTCOME_AWARENESS", "AD_RECALL_LIFT", "LEARN_MORE"),
        "REACH": ("OUTCOME_AWARENESS", "REACH", "LEARN_MORE"),
        "TRAFFIC": ("OUTCOME_TRAFFIC", "LINK_CLICKS", "LEARN_MORE"),
        "SALES": ("OUTCOME_SALES", "OFFSITE_CONVERSIONS", "SHOP_NOW"),
    }
    mapped_obj, mapped_opt, mapped_cta = goal_map.get(
        goal_key,
        ("OUTCOME_ENGAGEMENT" if is_whatsapp else "OUTCOME_LEADS", "CONVERSATIONS" if is_whatsapp else "LEAD_GENERATION", "WHATSAPP_MESSAGE" if is_whatsapp else "LEARN_MORE"),
    )

    objective = req.objective or mapped_obj
    opt_goal = req.optimization_goal or mapped_opt
    cta = req.call_to_action or mapped_cta

    promoted_object: Optional[dict] = None
    if is_whatsapp:
        promoted_object = {"page_id": resolved_page_id}
        wa_num = (req.whatsapp_phone_number or client.whatsapp_number or "").replace("+", "").replace(" ", "").strip()
        if wa_num:
            promoted_object["whatsapp_phone_number"] = wa_num

    scope = (req.geo_scope or "LOCAL").strip().upper()
    custom_locs = req.custom_locations if scope == "LOCAL" and req.custom_locations else None
    cities = None
    countries_list = None
    if scope in {"NATIONAL", "INTERNATIONAL"}:
        countries_list = [c.strip().upper() for c in req.countries if c.strip()] or [country]
    elif not custom_locs and req.city_key and req.city_key.strip():
        cities = [
            {
                "key": req.city_key.strip(),
                "radius": max(17, int(req.city_radius_km)),
                "distance_unit": "kilometer",
            }
        ]
    elif not custom_locs and req.countries:
        countries_list = [c.strip().upper() for c in req.countries if c.strip()]

    try:
        campaign_id = create_campaign(
            CampaignConfig(
                name=req.name,
                budget_daily_cents=int(round(req.budget_daily_usd * 100)),
                target_geo_country=country,
                optimization_goal=opt_goal,
                bid_strategy="LOWEST_COST_WITH_BID_CAP" if bid_cap_cents else "LOWEST_COST_WITHOUT_CAP",
                bid_cap_cents=bid_cap_cents,
                objective=objective,
                special_ad_categories=special_cats,
            ),
            ad_account_id=account.account_id,
        )
        ad_set_id = create_ad_set(
            AdSetConfig(
                campaign_id=campaign_id,
                name=f"{req.name} · AdSet 1",
                target_geo_country=country,
                target_geo_countries=countries_list,
                target_geo_cities=cities,
                target_custom_locations=custom_locs,
                optimization_goal=opt_goal,
                destination_type="WHATSAPP" if is_whatsapp else None,
                promoted_object=promoted_object,
                bid_cap_cents=bid_cap_cents,
                age_min=req.age_min,
                age_max=req.age_max,
                genders=req.genders or [1, 2],
                special_ad_categories=special_cats,
            ),
            ad_account_id=account.account_id,
        )
        creative_id = create_ad_creative(
            AdCreativeConfig(
                name=f"{req.name} · Creativo 1",
                image_b64=req.image_b64,
                image_url=req.image_url,
                headline=req.headline,
                body_text=req.body_text,
                call_to_action=cta,
                destination_url=req.destination_url,
                page_id=resolved_page_id,
                instagram_user_id=(req.instagram_user_id or client.meta_instagram_id or None),
                is_whatsapp=is_whatsapp,
            ),
            ad_account_id=account.account_id,
        )
        ad_id = create_ad(
            name=f"{req.name} · Anuncio 1",
            ad_set_id=ad_set_id,
            creative_id=creative_id,
            ad_account_id=account.account_id,
            status="PAUSED",
        )

        c = Campaign(
            id=str(uuid.uuid4()),
            client_id=client.id,
            platform="META",
            platform_campaign_id=campaign_id,
            platform_ad_set_id=ad_set_id,
            platform_ad_id=ad_id,
            platform_creative_id=creative_id,
            name=req.name,
            niche=client.niche,
            budget_daily_usd=req.budget_daily_usd,
            geo=client.city or country,
            status="PAUSED",
            objective=objective,
            kpi_mode=req.kpi_mode.upper(),
            target_cpl_usd=req.target_cpl_usd or client.target_cpl_usd or bm.meta_cpl_usd,
            target_roas=req.target_roas or 2.0,
            image_prompt_used=req.image_prompt_used,
            ad_copy_used=req.ad_copy_used or req.body_text,
            db_pattern_reference=req.db_pattern_reference,
            ai_confidence_score=req.ai_confidence_score,
            compliance_score=compliance.score,
            created_at=utcnow(),
        )
        db.add(c)
        db.commit()
        return {
            "status": "CREATED_PAUSED",
            "campaign_id": campaign_id,
            "ad_set_id": ad_set_id,
            "creative_id": creative_id,
            "ad_id": ad_id,
            "adquantum_id": c.id,
            "compliance": compliance.model_dump(),
        }
    except Exception as exc:
        logger.exception("Error lanzando campaña Meta: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/campaigns", tags=["campaigns"])
def list_campaigns(
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    from modules.rl_monitor import ROASThresholds, evaluate_campaign_health

    campaigns = (
        db.query(Campaign)
        .filter(Campaign.client_id == client.id)
        .order_by(Campaign.created_at.desc())
        .all()
    )
    result = []
    for c in campaigns:
        health_data = None
        if c.ctr is not None or c.roas is not None or (c.spend_total_usd or 0) > 0:
            thresholds = ROASThresholds(
                target_cpl_usd=c.target_cpl_usd or get_niche_benchmark(c.niche).meta_cpl_usd,
                healthy_min=c.target_roas or 2.0,
            )
            h = evaluate_campaign_health(
                c.platform_campaign_id or c.id,
                c.name,
                c.ctr or 0.0,
                c.roas or 0.0,
                c.spend_total_usd or 0.0,
                thresholds=thresholds,
                kpi_mode=c.kpi_mode or "LEAD_GEN",
                niche=c.niche,
                leads=c.leads or 0,
                cpl_usd=c.cpl_usd,
                frequency=c.frequency or 0.0,
                impressions=c.impressions or 0,
            )
            health_data = h.model_dump()

        pending_swaps = (
            db.query(SwapProposal)
            .filter(
                SwapProposal.campaign_id == c.id,
                SwapProposal.status == "PENDING_APPROVAL",
            )
            .count()
        )
        result.append(
            {
                "id": c.id,
                "platform": c.platform,
                "platform_campaign_id": c.platform_campaign_id,
                "name": c.name,
                "niche": c.niche,
                "status": c.status,
                "kpi_mode": c.kpi_mode,
                "budget_daily_usd": c.budget_daily_usd,
                "target_cpl_usd": c.target_cpl_usd,
                "roas": c.roas,
                "ctr": c.ctr,
                "cpl_usd": c.cpl_usd,
                "frequency": c.frequency,
                "spend_total_usd": c.spend_total_usd,
                "impressions": c.impressions,
                "clicks": c.clicks,
                "leads": c.leads,
                "compliance_score": c.compliance_score,
                "health": health_data["status"] if health_data else None,
                "health_detail": health_data,
                "pending_swaps": pending_swaps,
                "swap_count": c.swap_count,
                "promoted_to_vectordb": c.promoted_to_vectordb,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
        )
    return {"campaigns": result, "total": len(result)}


class CreateLocalCampaignRequest(BaseModel):
    """Registra una campaña Meta Ads en el panel AdQuantum para monitoreo RL."""
    name: str
    budget_daily_usd: float = Field(gt=0)
    kpi_mode: str = "LEAD_GEN"
    target_cpl_usd: Optional[float] = None
    ad_copy_used: Optional[str] = None
    image_prompt_used: Optional[str] = None
    db_pattern_reference: Optional[str] = None


@app.post("/api/campaigns/register", tags=["campaigns"])
def register_campaign(
    req: CreateLocalCampaignRequest,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    bm = get_niche_benchmark(client.niche)
    c = Campaign(
        id=str(uuid.uuid4()),
        client_id=client.id,
        platform="META",
        name=req.name,
        niche=client.niche or "general",
        budget_daily_usd=req.budget_daily_usd,
        geo=client.country or "MX",
        status="ACTIVE",
        kpi_mode=req.kpi_mode.upper(),
        target_cpl_usd=req.target_cpl_usd or client.target_cpl_usd or bm.meta_cpl_usd,
        target_roas=2.0,
        ad_copy_used=req.ad_copy_used,
        image_prompt_used=req.image_prompt_used,
        db_pattern_reference=req.db_pattern_reference,
        created_at=utcnow(),
        activated_at=utcnow(),
    )
    db.add(c)
    db.commit()
    return {"adquantum_id": c.id, "name": c.name, "status": c.status}


class CampaignMetricsUpdate(BaseModel):
    spend_total_usd: float = Field(ge=0)
    impressions: int = Field(default=0, ge=0)
    clicks: int = Field(default=0, ge=0)
    ctr: Optional[float] = Field(default=None, ge=0)
    leads: int = Field(default=0, ge=0)
    frequency: float = Field(default=0.0, ge=0)
    roas: float = Field(default=0.0, ge=0)
    conversions_value_usd: float = Field(default=0.0, ge=0)


@app.post("/api/campaigns/{campaign_id}/metrics", tags=["optimization"])
def update_campaign_metrics(
    campaign_id: str,
    metrics: CampaignMetricsUpdate,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    """Actualiza métricas de Meta, evalúa salud RL, calcula fatiga y registra bitácora."""
    from modules.rl_monitor import ROASThresholds, evaluate_campaign_health

    campaign = (
        db.query(Campaign)
        .filter(Campaign.id == campaign_id, Campaign.client_id == client.id)
        .first()
    )
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaña no encontrada.")

    computed_ctr = (
        metrics.ctr
        if metrics.ctr is not None
        else (round((metrics.clicks / metrics.impressions) * 100, 2) if metrics.impressions > 0 else 0.0)
    )
    computed_cpl = round(metrics.spend_total_usd / metrics.leads, 2) if metrics.leads > 0 else None
    computed_cpc = round(metrics.spend_total_usd / metrics.clicks, 2) if metrics.clicks > 0 else None
    computed_roas = (
        metrics.roas
        if metrics.roas > 0
        else (
            round(metrics.conversions_value_usd / metrics.spend_total_usd, 2)
            if metrics.spend_total_usd > 0 and metrics.conversions_value_usd > 0
            else 0.0
        )
    )

    campaign.spend_total_usd = metrics.spend_total_usd
    campaign.impressions = metrics.impressions
    campaign.clicks = metrics.clicks
    campaign.ctr = computed_ctr
    campaign.cpc_usd = computed_cpc
    campaign.leads = metrics.leads
    campaign.cpl_usd = computed_cpl
    campaign.frequency = metrics.frequency
    campaign.roas = computed_roas
    campaign.conversions_value_usd = metrics.conversions_value_usd
    campaign.last_monitored_at = utcnow()

    bm = get_niche_benchmark(campaign.niche)
    thresholds = ROASThresholds(
        target_cpl_usd=campaign.target_cpl_usd or bm.meta_cpl_usd,
        healthy_min=campaign.target_roas or 2.0,
    )
    health = evaluate_campaign_health(
        campaign.platform_campaign_id or campaign.id,
        campaign.name,
        computed_ctr,
        computed_roas,
        metrics.spend_total_usd,
        thresholds=thresholds,
        kpi_mode=campaign.kpi_mode or "LEAD_GEN",
        niche=campaign.niche,
        leads=metrics.leads,
        cpl_usd=computed_cpl,
        frequency=metrics.frequency,
        impressions=metrics.impressions,
    )

    db.add(
        OptimizationLog(
            id=str(uuid.uuid4()),
            campaign_id=campaign.id,
            event_type="HEALTH_CHECK",
            health_status=health.status,
            health_score=health.health_score,
            fatigue_score=health.fatigue_score,
            metrics_snapshot_json=json.dumps(metrics.model_dump()),
            summary="; ".join(health.reasons),
            created_at=utcnow(),
        )
    )
    db.commit()
    return {"campaign_id": campaign.id, "health": health.model_dump()}


@app.post("/api/campaigns/{campaign_id}/sync", tags=["optimization"])
def sync_meta_campaign_metrics(
    campaign_id: str,
    date_preset: str = "last_7d",
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    """Sincroniza métricas en vivo desde Meta Graph API Insights y corre el monitor RL."""
    from modules.meta_trader import get_campaign_insights

    campaign = (
        db.query(Campaign)
        .filter(Campaign.id == campaign_id, Campaign.client_id == client.id)
        .first()
    )
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaña no encontrada.")
    if not campaign.platform_campaign_id:
        raise HTTPException(status_code=400, detail="Esta campaña aún no está vinculada a un ID real de Meta Ads.")

    insights = get_campaign_insights(campaign.platform_campaign_id, date_preset=date_preset)
    if not insights:
        return {"campaign_id": campaign.id, "synced": False, "message": "Sin insights aún en Meta."}

    return update_campaign_metrics(
        campaign_id=campaign.id,
        metrics=CampaignMetricsUpdate(
            spend_total_usd=insights.get("spend_usd", 0.0),
            impressions=insights.get("impressions", 0),
            clicks=insights.get("clicks", 0),
            ctr=insights.get("ctr", 0.0),
            leads=insights.get("leads", 0),
            frequency=insights.get("frequency", 0.0),
            roas=insights.get("roas", 0.0),
        ),
        client=client,
        db=db,
    )


class StatusUpdateRequest(BaseModel):
    status: str  # "ACTIVE" | "PAUSED" | "ENDED"
    sync_remote: bool = False


@app.patch("/api/campaigns/{campaign_id}/status", tags=["campaigns"])
def toggle_campaign_status(
    campaign_id: str,
    req: StatusUpdateRequest,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    """Pausa o activa una campaña en Meta Ads y en AdQuantum con registro de auditoría."""
    new_status = req.status.strip().upper()
    if new_status not in {"ACTIVE", "PAUSED", "ENDED"}:
        raise HTTPException(status_code=400, detail="Estado permitido: ACTIVE, PAUSED o ENDED.")

    campaign = (
        db.query(Campaign)
        .filter(Campaign.id == campaign_id, Campaign.client_id == client.id)
        .first()
    )
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaña no encontrada.")

    remote_result = None
    if req.sync_remote and campaign.platform_campaign_id and new_status in {"ACTIVE", "PAUSED"}:
        from modules.meta_trader import update_campaign_status

        remote_result = update_campaign_status(campaign.platform_campaign_id, new_status)

    old_status = campaign.status
    campaign.status = new_status
    if new_status == "ACTIVE" and not campaign.activated_at:
        campaign.activated_at = utcnow()

    db.add(
        OptimizationLog(
            id=str(uuid.uuid4()),
            campaign_id=campaign.id,
            event_type="STATUS_CHANGE",
            summary=f"Cambio de estado: {old_status} -> {new_status}",
            created_at=utcnow(),
        )
    )
    db.commit()
    return {"campaign_id": campaign.id, "status": campaign.status, "remote_result": remote_result}


class ProposeSwapRequest(BaseModel):
    ai_provider: str = "auto"


@app.get("/api/campaigns/{campaign_id}/swaps", tags=["optimization"])
def list_campaign_swaps(
    campaign_id: str,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    """Lista las propuestas de Creative Swap y la bitácora RL de una campaña."""
    campaign = (
        db.query(Campaign)
        .filter(Campaign.id == campaign_id, Campaign.client_id == client.id)
        .first()
    )
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaña no encontrada.")

    proposals = (
        db.query(SwapProposal)
        .filter(SwapProposal.campaign_id == campaign.id)
        .order_by(SwapProposal.created_at.desc())
        .all()
    )
    logs = (
        db.query(OptimizationLog)
        .filter(OptimizationLog.campaign_id == campaign.id)
        .order_by(OptimizationLog.created_at.desc())
        .limit(20)
        .all()
    )
    return {
        "campaign_id": campaign.id,
        "proposals": [
            {
                "id": p.id,
                "status": p.status,
                "diagnosis": p.diagnosis,
                "proposed_prompts": json.loads(p.proposed_prompts_json or "[]"),
                "proposed_copies": json.loads(p.proposed_copies_json or "[]"),
                "vector_pattern_id": p.vector_pattern_id,
                "compliance_score": p.compliance_score,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in proposals
        ],
        "logs": [
            {
                "id": l.id,
                "event_type": l.event_type,
                "health_status": l.health_status,
                "health_score": l.health_score,
                "fatigue_score": l.fatigue_score,
                "summary": l.summary,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ],
    }


@app.post("/api/campaigns/{campaign_id}/swap/propose", tags=["optimization"])
def propose_creative_swap(
    campaign_id: str,
    req: Optional[ProposeSwapRequest] = None,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    """Genera propuesta de Creative Swap basada en RL + Vector DB para aprobación humana."""
    from modules.rl_monitor import ROASThresholds, build_creative_swap_proposal, evaluate_campaign_health

    campaign = (
        db.query(Campaign)
        .filter(Campaign.id == campaign_id, Campaign.client_id == client.id)
        .first()
    )
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaña no encontrada.")

    bm = get_niche_benchmark(campaign.niche)
    health = evaluate_campaign_health(
        campaign.platform_campaign_id or campaign.id,
        campaign.name,
        campaign.ctr or 0.0,
        campaign.roas or 0.0,
        campaign.spend_total_usd or 0.0,
        thresholds=ROASThresholds(target_cpl_usd=campaign.target_cpl_usd or bm.meta_cpl_usd),
        kpi_mode=campaign.kpi_mode or "LEAD_GEN",
        niche=campaign.niche,
        leads=campaign.leads or 0,
        cpl_usd=campaign.cpl_usd,
        frequency=campaign.frequency or 0.0,
        impressions=campaign.impressions or 0,
    )

    draft = build_creative_swap_proposal(
        campaign_id=campaign.id,
        campaign_name=campaign.name,
        niche=campaign.niche or "general",
        geo=campaign.geo or "MX",
        budget_daily_usd=campaign.budget_daily_usd or 25.0,
        health=health,
        previous_copy=campaign.ad_copy_used,
        ai_provider=req.ai_provider if req else "auto",
    )

    proposal = SwapProposal(
        id=str(uuid.uuid4()),
        campaign_id=campaign.id,
        status="PENDING_APPROVAL",
        diagnosis=draft.diagnosis,
        proposed_prompts_json=json.dumps(draft.new_image_prompts, ensure_ascii=False),
        proposed_copies_json=json.dumps(draft.new_ad_copies, ensure_ascii=False),
        vector_pattern_id=draft.vector_pattern_id,
        compliance_score=draft.compliance_score,
        created_at=utcnow(),
    )
    db.add(proposal)
    db.add(
        OptimizationLog(
            id=str(uuid.uuid4()),
            campaign_id=campaign.id,
            event_type="SWAP_PROPOSED",
            health_status=health.status,
            health_score=health.health_score,
            fatigue_score=health.fatigue_score,
            summary=f"Propuesta Creative Swap {proposal.id[:8]} creada ({draft.ai_provider}).",
            created_at=utcnow(),
        )
    )
    db.commit()

    return {
        "proposal_id": proposal.id,
        "status": proposal.status,
        "draft": draft.model_dump(),
    }


class ResolveSwapRequest(BaseModel):
    decision: str = "APPROVE"
    selected_copy_index: int = 0
    new_meta_creative_id: Optional[str] = None
    notes: Optional[str] = None


@app.post("/api/campaigns/{campaign_id}/swap/{proposal_id}/resolve", tags=["optimization"])
def resolve_creative_swap(
    campaign_id: str,
    proposal_id: str,
    req: ResolveSwapRequest,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    """Aprueba (y opcionalmente ejecuta en Meta) o rechaza una propuesta de Creative Swap."""
    campaign = (
        db.query(Campaign)
        .filter(Campaign.id == campaign_id, Campaign.client_id == client.id)
        .first()
    )
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaña no encontrada.")

    proposal = (
        db.query(SwapProposal)
        .filter(SwapProposal.id == proposal_id, SwapProposal.campaign_id == campaign.id)
        .first()
    )
    if not proposal:
        raise HTTPException(status_code=404, detail="Propuesta de swap no encontrada.")

    decision = req.decision.strip().upper()
    if decision not in {"APPROVE", "REJECT"}:
        raise HTTPException(status_code=400, detail="Decisión permitida: APPROVE o REJECT.")

    proposal.resolved_at = utcnow()
    proposal.execution_notes = req.notes

    remote_swap = None
    if decision == "APPROVE":
        copies = json.loads(proposal.proposed_copies_json or "[]")
        prompts = json.loads(proposal.proposed_prompts_json or "[]")
        if copies:
            idx = max(0, min(req.selected_copy_index, len(copies) - 1))
            campaign.ad_copy_used = copies[idx]
        if prompts:
            idx = max(0, min(req.selected_copy_index, len(prompts) - 1))
            campaign.image_prompt_used = prompts[idx]
        campaign.swap_count = (campaign.swap_count or 0) + 1

        if req.new_meta_creative_id and campaign.platform_ad_id:
            from modules.meta_trader import swap_ad_creative

            remote_swap = swap_ad_creative(campaign.platform_ad_id, req.new_meta_creative_id)
            campaign.platform_creative_id = req.new_meta_creative_id
            proposal.status = "EXECUTED"
        else:
            proposal.status = "APPROVED"

        db.add(
            OptimizationLog(
                id=str(uuid.uuid4()),
                campaign_id=campaign.id,
                event_type="SWAP_EXECUTED",
                summary=f"Creative Swap #{campaign.swap_count} aplicado ({proposal.status}).",
                created_at=utcnow(),
            )
        )
    else:
        proposal.status = "REJECTED"

    db.commit()
    return {
        "proposal_id": proposal.id,
        "status": proposal.status,
        "swap_count": campaign.swap_count,
        "remote_swap": remote_swap,
    }


@app.post("/api/campaigns/{campaign_id}/promote-winner", tags=["optimization"])
def promote_campaign_winner(
    campaign_id: str,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    """Cierra el flywheel de aprendizaje: promueve una campaña ganadora de Meta a Vector DB."""
    from modules.vector_db import promote_winning_campaign_to_vectordb

    campaign = (
        db.query(Campaign)
        .filter(Campaign.id == campaign_id, Campaign.client_id == client.id)
        .first()
    )
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaña no encontrada.")

    pattern = promote_winning_campaign_to_vectordb(
        campaign_id=campaign.id,
        niche=campaign.niche or "general",
        platform="META",
        ad_copy=campaign.ad_copy_used or campaign.name,
        visual_style=campaign.image_prompt_used or f"Ganador de {campaign.niche}",
        ctr=campaign.ctr or 1.8,
        roas=campaign.roas,
        cpl_usd=campaign.cpl_usd,
    )
    campaign.promoted_to_vectordb = True
    db.add(
        OptimizationLog(
            id=str(uuid.uuid4()),
            campaign_id=campaign.id,
            event_type="WINNER_PROMOTED",
            summary=f"Campaña promovida a Vector DB como patrón '{pattern.id}'.",
            created_at=utcnow(),
        )
    )
    db.commit()
    return {"message": "Patrón ganador indexado en market_intelligence.", "pattern": pattern.model_dump()}


# ---------------------------------------------------------------------------
# AGENCY ADMIN COMMAND CENTER (Virtuoso Growth Marketing)
# ---------------------------------------------------------------------------

class AdminVerifyRequest(BaseModel):
    client_id: str
    platform: str = "META"
    admin_key: Optional[str] = None
    verify_live: bool = False


@app.post("/api/admin/verify-account", tags=["admin"])
def admin_verify(
    req: AdminVerifyRequest,
    x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key"),
    db: Session = Depends(get_db),
):
    provided_key = x_admin_key or req.admin_key
    if not verify_admin_key(provided_key):
        raise HTTPException(status_code=403, detail="Acceso denegado.")

    account = (
        db.query(AdAccount)
        .filter(AdAccount.client_id == req.client_id, AdAccount.platform == "META")
        .first()
    )
    if not account:
        raise HTTPException(status_code=404, detail="Cuenta Meta no encontrada.")

    live_check = None
    if req.verify_live:
        from modules.meta_trader import verify_ad_account

        live_check = verify_ad_account(account.account_id)
        if not live_check.get("has_access"):
            raise HTTPException(
                status_code=400,
                detail={"message": "Sin acceso live a la cuenta Meta.", "check": live_check},
            )

    account.is_verified = True
    account.verified_at = utcnow()
    db.commit()
    return {"message": "Cuenta Meta verificada.", "account_id": account.account_id, "live_check": live_check}


@app.get("/api/agency/overview", tags=["admin"])
def agency_overview(
    request: Request,
    x_admin_key: Optional[str] = Header(default=None, alias="X-Admin-Key"),
    db: Session = Depends(get_db),
):
    """Panel ejecutivo consolidado de Virtuoso Growth Marketing (Meta Ads)."""
    if not _has_admin_access(request, x_admin_key, db):
        raise HTTPException(status_code=403, detail="Se requiere rol ADMIN o X-Admin-Key válida.")

    clients = db.query(Client).all()
    campaigns = db.query(Campaign).all()
    pending_swaps = db.query(SwapProposal).filter(SwapProposal.status == "PENDING_APPROVAL").count()

    total_spend = round(sum((c.spend_total_usd or 0.0) for c in campaigns), 2)
    total_leads = sum((c.leads or 0) for c in campaigns)
    avg_cpl = round(total_spend / total_leads, 2) if total_leads > 0 else None
    active_count = sum(1 for c in campaigns if c.status == "ACTIVE")

    return {
        "agency": "Virtuoso Growth Marketing",
        "platform_focus": "META_ADS",
        "total_clients": len(clients),
        "total_campaigns": len(campaigns),
        "active_campaigns": active_count,
        "total_spend_usd": total_spend,
        "total_leads": total_leads,
        "blended_cpl_usd": avg_cpl,
        "pending_swap_approvals": pending_swaps,
        "clients_summary": [
            {
                "id": cl.id,
                "business_name": cl.business_name or cl.name,
                "niche": cl.niche,
                "city": cl.city,
                "campaigns_count": sum(1 for c in campaigns if c.client_id == cl.id),
            }
            for cl in clients
        ],
    }


class IngestRequest(BaseModel):
    niche: str
    country: str = "MX"
    min_days_active: int = 30
    custom_keywords: Optional[list[str]] = None


@app.post("/api/admin/seed-vectordb", tags=["admin"], dependencies=[Depends(require_admin)])
def admin_seed_vectordb():
    """Inicializa y siembra la colección market_intelligence en Qdrant de producción (idempotente)."""
    from modules.vector_db import get_vector_backend_status, seed_database

    seed_database()
    return {"message": "Seed de market_intelligence completado.", "vector_db": get_vector_backend_status()}


@app.post("/api/admin/rl-sweep", tags=["admin"], dependencies=[Depends(require_admin)])
def admin_rl_sweep(date_preset: str = "last_7d", db: Session = Depends(get_db)):
    """
    Barrido automático RL sobre todas las campañas ACTIVE con ID real de Meta Ads.
    Diseñado para ser invocado por n8n (virtuosomkt.app.n8n.cloud) o Railway Cron.
    """
    from modules.meta_trader import get_campaign_insights
    from modules.rl_monitor import ROASThresholds, evaluate_campaign_health

    active_campaigns = (
        db.query(Campaign)
        .filter(Campaign.status == "ACTIVE", Campaign.platform_campaign_id.isnot(None))
        .all()
    )
    evaluated = []
    for c in active_campaigns:
        try:
            ins = get_campaign_insights(c.platform_campaign_id, date_preset=date_preset)
            if not ins:
                continue
            c.spend_total_usd = ins.get("spend_usd", 0.0)
            c.impressions = ins.get("impressions", 0)
            c.clicks = ins.get("clicks", 0)
            c.ctr = ins.get("ctr", 0.0)
            c.leads = ins.get("leads", 0)
            c.cpl_usd = ins.get("cpl_usd")
            c.frequency = ins.get("frequency", 0.0)
            c.roas = ins.get("roas", 0.0)
            c.last_monitored_at = utcnow()

            bm = get_niche_benchmark(c.niche)
            health = evaluate_campaign_health(
                c.platform_campaign_id,
                c.name,
                c.ctr or 0.0,
                c.roas or 0.0,
                c.spend_total_usd or 0.0,
                thresholds=ROASThresholds(target_cpl_usd=c.target_cpl_usd or bm.meta_cpl_usd),
                kpi_mode=c.kpi_mode or "LEAD_GEN",
                niche=c.niche,
                leads=c.leads or 0,
                cpl_usd=c.cpl_usd,
                frequency=c.frequency or 0.0,
                impressions=c.impressions or 0,
            )
            db.add(
                OptimizationLog(
                    id=str(uuid.uuid4()),
                    campaign_id=c.id,
                    event_type="HEALTH_CHECK",
                    health_status=health.status,
                    health_score=health.health_score,
                    fatigue_score=health.fatigue_score,
                    summary="; ".join(health.reasons),
                    created_at=utcnow(),
                )
            )
            evaluated.append({"campaign_id": c.id, "name": c.name, "status": health.status, "health_score": health.health_score})
        except Exception as exc:
            logger.error("Error en rl-sweep para campaña %s: %s", c.id, exc)
            evaluated.append({"campaign_id": c.id, "name": c.name, "error": str(exc)})

    db.commit()
    return {"checked": len(evaluated), "results": evaluated}


@app.post("/api/intelligence/ingest", tags=["admin"], dependencies=[Depends(require_admin)])
def trigger_intelligence_ingestion(req: IngestRequest):
    """Dispara ingesta de anuncios ganadores de Meta Ads Library para un nicho."""
    from modules.scraper import ingest_competitor_ads_to_vectordb

    try:
        indexed = ingest_competitor_ads_to_vectordb(
            niche=req.niche,
            country=req.country,
            min_days_active=req.min_days_active,
            custom_keywords=req.custom_keywords,
        )
        return {"niche": normalize_niche(req.niche), "patterns_indexed": indexed}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ---------------------------------------------------------------------------
# PUBLICACIONES ORGÁNICAS AUTOMATIZADAS CON IA (v3.4)
# ---------------------------------------------------------------------------

def _serialize_social_post(p: SocialPost) -> dict:
    return {
        "id": p.id,
        "platform": p.platform,
        "page_id": p.page_id,
        "topic": p.topic,
        "content_pillar": p.content_pillar,
        "hook": p.hook,
        "caption": p.caption,
        "hashtags": json.loads(p.hashtags_json or "[]"),
        "cta": p.cta,
        "image_prompt": p.image_prompt,
        "has_image": bool(p.image_b64),
        "image_b64": p.image_b64,
        "suggested_schedule": p.suggested_schedule,
        "status": p.status,
        "scheduled_for": p.scheduled_for.isoformat() if p.scheduled_for else None,
        "published_at": p.published_at.isoformat() if p.published_at else None,
        "meta_post_id": p.meta_post_id,
        "compliance_score": p.compliance_score,
        "error_message": p.error_message,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


class GenerateSocialPostsRequest(BaseModel):
    topic: str = Field(min_length=4, max_length=600)
    count: int = Field(default=3, ge=1, le=5)
    tone: str = "profesional, cercano y persuasivo"
    niche: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    save_as_drafts: bool = True
    ai_provider: str = "auto"


class SaveSocialPostRequest(BaseModel):
    id: Optional[str] = None
    platform: str = "FACEBOOK"
    page_id: Optional[str] = None
    topic: str
    content_pillar: Optional[str] = None
    hook: Optional[str] = None
    caption: str
    hashtags: list[str] = Field(default_factory=list)
    cta: Optional[str] = None
    image_prompt: Optional[str] = None
    image_b64: Optional[str] = None
    suggested_schedule: Optional[str] = None
    scheduled_for: Optional[str] = None


class PublishSocialPostRequest(BaseModel):
    page_id: Optional[str] = None
    scheduled_for: Optional[str] = None  # ISO-8601 UTC opcional para programar en Meta
    include_hashtags: bool = True


@app.post("/api/social/generate", tags=["social"])
def generate_social_posts_endpoint(
    req: GenerateSocialPostsRequest,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    """Genera publicaciones orgánicas listas para Facebook/Instagram con IA y cumplimiento COFEPRIS."""
    from modules.social_publisher import generate_social_posts

    effective_niche = normalize_niche(req.niche or client.niche)
    effective_country = (req.country or client.country or "MX").upper()
    effective_city = (req.city or client.city or "").strip()

    try:
        pack = generate_social_posts(
            topic=req.topic,
            niche=effective_niche,
            business_name=client.business_name or client.name,
            city=effective_city,
            country=effective_country,
            tone=req.tone,
            count=req.count,
            ai_provider=req.ai_provider,
        )

        saved_posts: list[dict] = []
        if req.save_as_drafts:
            for item in pack["posts"]:
                row = SocialPost(
                    id=str(uuid.uuid4()),
                    client_id=client.id,
                    platform=str(item.get("platform", "FACEBOOK")).upper(),
                    page_id=client.meta_page_id,
                    topic=req.topic.strip(),
                    content_pillar=item.get("content_pillar"),
                    hook=item.get("hook"),
                    caption=item["caption"],
                    hashtags_json=json.dumps(item.get("hashtags", []), ensure_ascii=False),
                    cta=item.get("cta"),
                    image_prompt=item.get("image_prompt"),
                    suggested_schedule=item.get("suggested_schedule"),
                    status="DRAFT",
                    compliance_score=item.get("compliance_score"),
                    created_at=utcnow(),
                )
                db.add(row)
                saved_posts.append(_serialize_social_post(row))
            db.commit()
        else:
            saved_posts = pack["posts"]

        return {
            "niche": effective_niche,
            "ai_provider": pack["ai_provider"],
            "posts": saved_posts,
        }
    except Exception as exc:
        logger.exception("Error generando publicaciones IA: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/social/posts", tags=["social"])
def list_social_posts(
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(SocialPost)
        .filter(SocialPost.client_id == client.id)
        .order_by(SocialPost.created_at.desc())
        .limit(50)
        .all()
    )
    return {"posts": [_serialize_social_post(r) for r in rows], "total": len(rows)}


@app.post("/api/social/posts", tags=["social"])
def save_social_post(
    req: SaveSocialPostRequest,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    from datetime import datetime as _dt

    scheduled_dt = None
    if req.scheduled_for:
        try:
            scheduled_dt = _dt.fromisoformat(req.scheduled_for.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de fecha scheduled_for inválido (usa ISO-8601).")

    post: Optional[SocialPost] = None
    if req.id:
        post = (
            db.query(SocialPost)
            .filter(SocialPost.id == req.id, SocialPost.client_id == client.id)
            .first()
        )
    if post:
        post.platform = req.platform.upper()
        post.page_id = req.page_id or post.page_id or client.meta_page_id
        post.topic = req.topic
        post.content_pillar = req.content_pillar
        post.hook = req.hook
        post.caption = req.caption
        post.hashtags_json = json.dumps(req.hashtags, ensure_ascii=False)
        post.cta = req.cta
        post.image_prompt = req.image_prompt
        if req.image_b64 is not None:
            post.image_b64 = req.image_b64
        post.suggested_schedule = req.suggested_schedule
        post.scheduled_for = scheduled_dt
    else:
        post = SocialPost(
            id=str(uuid.uuid4()),
            client_id=client.id,
            platform=req.platform.upper(),
            page_id=req.page_id or client.meta_page_id,
            topic=req.topic,
            content_pillar=req.content_pillar,
            hook=req.hook,
            caption=req.caption,
            hashtags_json=json.dumps(req.hashtags, ensure_ascii=False),
            cta=req.cta,
            image_prompt=req.image_prompt,
            image_b64=req.image_b64,
            suggested_schedule=req.suggested_schedule,
            scheduled_for=scheduled_dt,
            status="DRAFT",
            created_at=utcnow(),
        )
        db.add(post)

    db.commit()
    db.refresh(post)
    return _serialize_social_post(post)


@app.post("/api/social/posts/{post_id}/publish", tags=["social"])
def publish_social_post_endpoint(
    post_id: str,
    req: Optional[PublishSocialPostRequest] = None,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    """Publica o programa una publicación en la Página de Facebook del cliente vía Meta Graph API."""
    from datetime import datetime as _dt
    from modules.social_publisher import publish_to_facebook_page

    post = (
        db.query(SocialPost)
        .filter(SocialPost.id == post_id, SocialPost.client_id == client.id)
        .first()
    )
    if not post:
        raise HTTPException(status_code=404, detail="Publicación no encontrada.")

    target_page_id = ((req.page_id if req else None) or post.page_id or client.meta_page_id or "").strip()
    if not target_page_id:
        raise HTTPException(
            status_code=400,
            detail="Configura tu ID de Página de Facebook (page_id) en tu perfil o en esta publicación antes de publicar.",
        )

    scheduled_dt = post.scheduled_for
    if req and req.scheduled_for:
        try:
            scheduled_dt = _dt.fromisoformat(req.scheduled_for.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(status_code=400, detail="Fecha de programación inválida (usa formato ISO-8601).")

    parts = []
    if post.hook:
        parts.append(post.hook.strip())
    parts.append(post.caption.strip())
    if post.cta:
        parts.append(f"👉 {post.cta.strip()}")
    if not req or req.include_hashtags:
        tags = json.loads(post.hashtags_json or "[]")
        if tags:
            parts.append(" ".join(str(t) for t in tags))
    full_message = "\n\n".join(p for p in parts if p)

    try:
        res = publish_to_facebook_page(
            page_id=target_page_id,
            message=full_message,
            image_b64=post.image_b64,
            scheduled_publish_time=scheduled_dt,
        )
        post.page_id = target_page_id
        post.status = res["status"]
        post.meta_post_id = res.get("meta_post_id")
        post.error_message = None
        if res["status"] == "PUBLISHED":
            post.published_at = utcnow()
        elif scheduled_dt:
            post.scheduled_for = scheduled_dt.replace(tzinfo=None)
        db.commit()
        db.refresh(post)
        return _serialize_social_post(post)
    except PermissionError as exc:
        post.status = "FAILED"
        post.error_message = str(exc)
        db.commit()
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        post.status = "FAILED"
        post.error_message = str(exc)
        db.commit()
        raise HTTPException(status_code=500, detail=str(exc))


@app.delete("/api/social/posts/{post_id}", tags=["social"])
def delete_social_post(
    post_id: str,
    client: Client = Depends(get_current_client),
    db: Session = Depends(get_db),
):
    post = (
        db.query(SocialPost)
        .filter(SocialPost.id == post_id, SocialPost.client_id == client.id)
        .first()
    )
    if not post:
        raise HTTPException(status_code=404, detail="Publicación no encontrada.")
    db.delete(post)
    db.commit()
    return {"deleted": True, "id": post_id}
