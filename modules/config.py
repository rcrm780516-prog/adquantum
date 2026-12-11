"""
modules/config.py
AdQuantum v3 — Configuración centralizada, secretos seguros y benchmarks Meta Ads (MX/LATAM)
para Virtuoso Growth Marketing.
"""

from __future__ import annotations

import hmac
import logging
import os
import secrets
import unicodedata
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger("adquantum.config")

_EPHEMERAL_DEV_JWT_SECRET: Optional[str] = None


def get_environment() -> str:
    """Retorna el entorno actual ('development', 'staging', 'production')."""
    return os.getenv("ENVIRONMENT", "development").strip().lower()


def is_development() -> bool:
    return get_environment() in {"development", "dev", "local", "test"}


def get_jwt_secret() -> str:
    """
    Obtiene el secreto JWT de forma segura.
    - En producción exige JWT_SECRET_KEY explícita.
    - En desarrollo genera una clave efímera segura si no existe.
    """
    global _EPHEMERAL_DEV_JWT_SECRET
    secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if secret and secret != "dev-secret":
        return secret

    if not is_development():
        raise EnvironmentError(
            "JWT_SECRET_KEY es obligatoria en producción y no puede usar un valor por defecto."
        )

    if _EPHEMERAL_DEV_JWT_SECRET is None:
        _EPHEMERAL_DEV_JWT_SECRET = secrets.token_urlsafe(48)
        logger.warning(
            "JWT_SECRET_KEY no configurada en entorno de desarrollo; usando clave efímera para esta sesión."
        )
    return _EPHEMERAL_DEV_JWT_SECRET


def verify_admin_key(provided_key: Optional[str]) -> bool:
    """Valida la clave administrativa de Virtuoso en tiempo constante. Rechaza claves vacías."""
    expected = os.getenv("VIRTUOSO_ADMIN_KEY", "").strip()
    if not expected or not provided_key:
        return False
    return hmac.compare_digest(provided_key.strip(), expected)


def get_meta_access_token(override_token: Optional[str] = None) -> str:
    """Obtiene el token de Meta (soporta VIRTUOSO_META_SYSTEM_TOKEN o META_ACCESS_TOKEN)."""
    token = (
        override_token
        or os.getenv("VIRTUOSO_META_SYSTEM_TOKEN")
        or os.getenv("META_ACCESS_TOKEN")
        or ""
    ).strip()
    if not token:
        raise EnvironmentError(
            "Configura VIRTUOSO_META_SYSTEM_TOKEN o META_ACCESS_TOKEN en las variables de entorno."
        )
    return token


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


# ---------------------------------------------------------------------------
# Benchmarks reales de Meta Ads (MX / LATAM) por nicho para Virtuoso
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class NicheBenchmark:
    key: str
    display_name: str
    category: str                  # "MEDICAL" | "WELLNESS" | "REAL_ESTATE" | "ECOMMERCE" | "GENERAL"
    default_kpi_mode: str          # "LEAD_GEN" | "ROAS"
    meta_cpm_usd: float            # CPM promedio USD en Meta MX/LATAM
    meta_ctr_pct: float            # CTR saludable (%)
    meta_cpl_usd: float            # CPL objetivo USD en Meta
    default_close_rate: float      # Tasa cierre lead -> paciente/cliente
    avg_ticket_usd: float          # Ticket promedio estimado USD
    requires_cofepris: bool        # Aplica normativa sanitaria COFEPRIS en MX
    meta_special_category: Optional[str] = None  # e.g. "HOUSING"
    recommended_feed_split: float = 0.60         # % presupuesto Feed (1:1 / 4:5) vs Reels/Stories (9:16)


NICHE_BENCHMARKS: dict[str, NicheBenchmark] = {
    "dermatología": NicheBenchmark(
        key="dermatología",
        display_name="Dermatología y Estética Médica",
        category="MEDICAL",
        default_kpi_mode="LEAD_GEN",
        meta_cpm_usd=4.8,
        meta_ctr_pct=1.65,
        meta_cpl_usd=6.5,
        default_close_rate=0.28,
        avg_ticket_usd=140.0,
        requires_cofepris=True,
        recommended_feed_split=0.55,
    ),
    "odontología": NicheBenchmark(
        key="odontología",
        display_name="Odontología y Cirugía Dental",
        category="MEDICAL",
        default_kpi_mode="LEAD_GEN",
        meta_cpm_usd=4.5,
        meta_ctr_pct=1.75,
        meta_cpl_usd=5.8,
        default_close_rate=0.30,
        avg_ticket_usd=220.0,
        requires_cofepris=True,
        recommended_feed_split=0.55,
    ),
    "traumatología": NicheBenchmark(
        key="traumatología",
        display_name="Traumatología y Ortopedia",
        category="MEDICAL",
        default_kpi_mode="LEAD_GEN",
        meta_cpm_usd=5.0,
        meta_ctr_pct=1.45,
        meta_cpl_usd=8.5,
        default_close_rate=0.25,
        avg_ticket_usd=350.0,
        requires_cofepris=True,
        recommended_feed_split=0.65,
    ),
    "pediatría": NicheBenchmark(
        key="pediatría",
        display_name="Pediatría y Salud Infantil",
        category="MEDICAL",
        default_kpi_mode="LEAD_GEN",
        meta_cpm_usd=3.8,
        meta_ctr_pct=1.90,
        meta_cpl_usd=4.5,
        default_close_rate=0.38,
        avg_ticket_usd=75.0,
        requires_cofepris=True,
        recommended_feed_split=0.55,
    ),
    "otorrinolaringología": NicheBenchmark(
        key="otorrinolaringología",
        display_name="Otorrinolaringología",
        category="MEDICAL",
        default_kpi_mode="LEAD_GEN",
        meta_cpm_usd=4.6,
        meta_ctr_pct=1.40,
        meta_cpl_usd=7.8,
        default_close_rate=0.30,
        avg_ticket_usd=160.0,
        requires_cofepris=True,
        recommended_feed_split=0.65,
    ),
    "urología": NicheBenchmark(
        key="urología",
        display_name="Urología y Salud Masculina",
        category="MEDICAL",
        default_kpi_mode="LEAD_GEN",
        meta_cpm_usd=5.2,
        meta_ctr_pct=1.35,
        meta_cpl_usd=9.0,
        default_close_rate=0.27,
        avg_ticket_usd=210.0,
        requires_cofepris=True,
        recommended_feed_split=0.70,
    ),
    "medicina_general": NicheBenchmark(
        key="medicina_general",
        display_name="Medicina General y Check-Ups",
        category="MEDICAL",
        default_kpi_mode="LEAD_GEN",
        meta_cpm_usd=3.9,
        meta_ctr_pct=1.80,
        meta_cpl_usd=4.8,
        default_close_rate=0.35,
        avg_ticket_usd=85.0,
        requires_cofepris=True,
        recommended_feed_split=0.60,
    ),
    "spa": NicheBenchmark(
        key="spa",
        display_name="Spa, Bienestar y Estética Corporal",
        category="WELLNESS",
        default_kpi_mode="LEAD_GEN",
        meta_cpm_usd=4.2,
        meta_ctr_pct=1.85,
        meta_cpl_usd=5.2,
        default_close_rate=0.32,
        avg_ticket_usd=110.0,
        requires_cofepris=False,
        recommended_feed_split=0.45,
    ),
    "real_estate": NicheBenchmark(
        key="real_estate",
        display_name="Bienes Raíces y Desarrollos Inmobiliarios",
        category="REAL_ESTATE",
        default_kpi_mode="LEAD_GEN",
        meta_cpm_usd=6.5,
        meta_ctr_pct=1.30,
        meta_cpl_usd=14.0,
        default_close_rate=0.04,
        avg_ticket_usd=4500.0,
        requires_cofepris=False,
        meta_special_category="HOUSING",
        recommended_feed_split=0.60,
    ),
    "ecommerce": NicheBenchmark(
        key="ecommerce",
        display_name="E-Commerce y Retail D2C",
        category="ECOMMERCE",
        default_kpi_mode="ROAS",
        meta_cpm_usd=5.5,
        meta_ctr_pct=1.70,
        meta_cpl_usd=7.0,
        default_close_rate=0.22,
        avg_ticket_usd=65.0,
        requires_cofepris=False,
        recommended_feed_split=0.50,
    ),
    "general": NicheBenchmark(
        key="general",
        display_name="Servicios y Negocios Locales",
        category="GENERAL",
        default_kpi_mode="LEAD_GEN",
        meta_cpm_usd=4.5,
        meta_ctr_pct=1.50,
        meta_cpl_usd=7.5,
        default_close_rate=0.22,
        avg_ticket_usd=150.0,
        requires_cofepris=False,
        recommended_feed_split=0.60,
    ),
}

_NICHE_ALIASES: dict[str, str] = {
    "dermatologia": "dermatología",
    "dermatologo": "dermatología",
    "estetica": "dermatología",
    "medicina estetica": "dermatología",
    "dental": "odontología",
    "dentista": "odontología",
    "odontologia": "odontología",
    "ortodoncia": "odontología",
    "cirugia dental": "odontología",
    "muelas": "odontología",
    "traumatologia": "traumatología",
    "ortopedia": "traumatología",
    "rodilla": "traumatología",
    "cirugia articular": "traumatología",
    "pediatria": "pediatría",
    "pediatra": "pediatría",
    "otorrinolaringologia": "otorrinolaringología",
    "otorrino": "otorrinolaringología",
    "urologia": "urología",
    "urologo": "urología",
    "medicina general": "medicina_general",
    "medicina_general": "medicina_general",
    "clinica": "medicina_general",
    "checkup": "medicina_general",
    "check-up": "medicina_general",
    "salud": "medicina_general",
    "medico": "medicina_general",
    "spa": "spa",
    "bienestar": "spa",
    "wellness": "spa",
    "inmobiliaria": "real_estate",
    "bienes raices": "real_estate",
    "real estate": "real_estate",
    "real_estate": "real_estate",
    "propiedades": "real_estate",
    "desarrollo inmobiliario": "real_estate",
    "ecommerce": "ecommerce",
    "e-commerce": "ecommerce",
    "tienda online": "ecommerce",
    "retail": "ecommerce",
    "general": "general",
}


def normalize_niche(niche: Optional[str]) -> str:
    """Normaliza cualquier variante o acento de nicho a su clave canónica."""
    if not niche:
        return "general"
    raw = niche.strip().lower()
    if raw in NICHE_BENCHMARKS:
        return raw
    stripped = _strip_accents(raw)
    if stripped in _NICHE_ALIASES:
        return _NICHE_ALIASES[stripped]
    for alias, canonical in _NICHE_ALIASES.items():
        if alias in stripped:
            return canonical
    return "general"


def get_niche_benchmark(niche: Optional[str]) -> NicheBenchmark:
    """Retorna los benchmarks de Meta Ads para un nicho (fallback a 'general')."""
    canonical = normalize_niche(niche)
    return NICHE_BENCHMARKS.get(canonical, NICHE_BENCHMARKS["general"])
