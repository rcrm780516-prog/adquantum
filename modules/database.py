"""
modules/database.py
AdQuantum v3 — Modelos de Base de Datos (SQLite en dev / PostgreSQL en producción).
Gestiona clientes, cuentas publicitarias, campañas, activos creativos,
historial de optimización RL y propuestas de Creative Swap con aprobación humana.

Setup inicial:
    python -c "from modules.database import create_tables; create_tables()"
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Generator, Optional

from cryptography.fernet import Fernet
from dotenv import load_dotenv
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
    inspect,
    text,
)
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker

load_dotenv()
logger = logging.getLogger(__name__)


def utcnow() -> datetime:
    """Retorna datetime UTC naive compatible con SQLite y PostgreSQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Engine y sesión
# ---------------------------------------------------------------------------

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./adquantum_dev.db")
# Compatibilidad con URLs postgres:// de Railway/Heroku
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
    pool_pre_ping=True,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ---------------------------------------------------------------------------
# Cifrado de tokens (Fernet AES-128)
# ---------------------------------------------------------------------------

def _get_cipher() -> Fernet:
    """Retorna el cipher Fernet con la clave del entorno."""
    key = os.getenv("TOKEN_ENCRYPTION_KEY")
    if not key:
        raise EnvironmentError(
            "TOKEN_ENCRYPTION_KEY no configurada. "
            "Generar con: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\""
        )
    return Fernet(key.encode())


def encrypt_token(token: str) -> str:
    """Cifra un token antes de guardarlo en la DB."""
    return _get_cipher().encrypt(token.encode()).decode()


def decrypt_token(encrypted: str) -> str:
    """Descifra un token de la DB para usarlo en API calls."""
    return _get_cipher().decrypt(encrypted.encode()).decode()


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------

class Client(Base):
    """
    Representa un cliente de Virtuoso Growth Marketing.
    Guarda su perfil, cuentas publicitarias, campañas y activos creativos.
    """
    __tablename__ = "clients"

    id = Column(String, primary_key=True)
    email = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)
    password_hash = Column(String)
    role = Column(String, default="CLIENT")            # "CLIENT" | "ADMIN"
    google_id = Column(String, unique=True, index=True)
    picture_url = Column(String)
    niche = Column(String)
    business_name = Column(String)
    city = Column(String)
    country = Column(String, default="MX")
    whatsapp_number = Column(String)
    meta_page_id = Column(String)
    meta_instagram_id = Column(String)
    avg_ticket_usd = Column(Float)
    target_cpl_usd = Column(Float)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)
    last_login = Column(DateTime)

    # Relaciones
    ad_accounts = relationship("AdAccount", back_populates="client", cascade="all, delete-orphan")
    campaigns = relationship("Campaign", back_populates="client", cascade="all, delete-orphan")
    creatives = relationship("CreativeAsset", back_populates="client", cascade="all, delete-orphan")
    social_posts = relationship("SocialPost", back_populates="client", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Client {self.email} | {self.niche}>"


class AdAccount(Base):
    """
    Cuenta publicitaria de Meta Ads de un cliente.
    Virtuoso opera mediante su Business Manager de agencia (VIRTUOSO_META_SYSTEM_TOKEN).
    """
    __tablename__ = "ad_accounts"

    id = Column(String, primary_key=True)
    client_id = Column(String, ForeignKey("clients.id"), nullable=False, index=True)
    platform = Column(String, nullable=False, default="META")
    account_id = Column(String, nullable=False)        # Meta: act_XXXXXXXXXX
    account_name = Column(String)
    currency = Column(String, default="MXN")
    is_verified = Column(Boolean, default=False)
    added_at = Column(DateTime, default=utcnow)
    verified_at = Column(DateTime)

    client = relationship("Client", back_populates="ad_accounts")

    def __repr__(self) -> str:
        return f"<AdAccount {self.platform}:{self.account_id} | verified:{self.is_verified}>"


class Campaign(Base):
    """
    Registro completo de cada campaña creada por AdQuantum.
    Incluye soporte dual (LEAD_GEN / ROAS) e identificadores completos de plataforma.
    """
    __tablename__ = "campaigns"

    id = Column(String, primary_key=True)
    client_id = Column(String, ForeignKey("clients.id"), nullable=False, index=True)
    platform = Column(String, nullable=False, default="META")
    platform_campaign_id = Column(String)                # ID real en Meta Ads
    platform_ad_set_id = Column(String)                  # Ad Set ID en Meta
    platform_ad_id = Column(String)                      # Ad ID en Meta (para swaps directos)
    platform_creative_id = Column(String)                # Creative ID actual en Meta
    name = Column(String, nullable=False)
    niche = Column(String)
    budget_daily_usd = Column(Float)
    geo = Column(String)
    status = Column(String, default="PAUSED")            # PAUSED | ACTIVE | ENDED
    objective = Column(String, default="OUTCOME_LEADS")
    kpi_mode = Column(String, default="LEAD_GEN")        # LEAD_GEN | ROAS
    target_cpl_usd = Column(Float)
    target_roas = Column(Float)

    # Métricas actualizadas por sincronización o webhook
    roas = Column(Float)
    ctr = Column(Float)
    cpc_usd = Column(Float)
    cpl_usd = Column(Float)
    frequency = Column(Float)
    spend_total_usd = Column(Float, default=0.0)
    impressions = Column(Integer, default=0)
    clicks = Column(Integer, default=0)
    leads = Column(Integer, default=0)
    conversions_value_usd = Column(Float, default=0.0)

    # Creativos, inteligencia y cumplimiento
    image_prompt_used = Column(Text)
    ad_copy_used = Column(Text)
    db_pattern_reference = Column(String)
    ai_confidence_score = Column(Float)
    compliance_score = Column(Integer)
    promoted_to_vectordb = Column(Boolean, default=False)

    # Timestamps y contadores
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)
    activated_at = Column(DateTime)
    last_monitored_at = Column(DateTime)
    swap_count = Column(Integer, default=0)

    client = relationship("Client", back_populates="campaigns")
    optimization_logs = relationship("OptimizationLog", back_populates="campaign", cascade="all, delete-orphan")
    swap_proposals = relationship("SwapProposal", back_populates="campaign", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Campaign {self.name} | {self.status} | CPL:{self.cpl_usd} | ROAS:{self.roas}>"


class CreativeAsset(Base):
    """Biblioteca de creativos generados por AdQuantum para cada cliente."""
    __tablename__ = "creative_assets"

    id = Column(String, primary_key=True)
    client_id = Column(String, ForeignKey("clients.id"), nullable=False, index=True)
    campaign_id = Column(String, ForeignKey("campaigns.id"), nullable=True, index=True)
    niche = Column(String)
    prompt = Column(Text, nullable=False)
    aspect_ratio = Column(String, default="1:1")
    model_used = Column(String)
    mime_type = Column(String, default="image/jpeg")
    image_b64 = Column(Text)                             # Puede omitirse si se guarda en storage externo
    status = Column(String, default="READY")             # READY | IN_USE | FATIGUED | ARCHIVED
    created_at = Column(DateTime, default=utcnow)

    client = relationship("Client", back_populates="creatives")


class OptimizationLog(Base):
    """Bitácora de decisiones del motor RL y eventos de optimización."""
    __tablename__ = "optimization_logs"

    id = Column(String, primary_key=True)
    campaign_id = Column(String, ForeignKey("campaigns.id"), nullable=False, index=True)
    event_type = Column(String, nullable=False)          # HEALTH_CHECK | SWAP_PROPOSED | SWAP_EXECUTED | STATUS_CHANGE | WINNER_PROMOTED
    health_status = Column(String)                       # LEARNING | HEALTHY | WARNING | SWAP_TRIGGERED
    health_score = Column(Integer)
    fatigue_score = Column(Integer)
    metrics_snapshot_json = Column(Text)
    summary = Column(Text)
    created_at = Column(DateTime, default=utcnow)

    campaign = relationship("Campaign", back_populates="optimization_logs")


class SwapProposal(Base):
    """Propuestas de Creative Swap generadas por el motor RL (Human-in-the-Loop)."""
    __tablename__ = "swap_proposals"

    id = Column(String, primary_key=True)
    campaign_id = Column(String, ForeignKey("campaigns.id"), nullable=False, index=True)
    status = Column(String, default="PENDING_APPROVAL")  # PENDING_APPROVAL | APPROVED | EXECUTED | REJECTED
    diagnosis = Column(Text, nullable=False)
    proposed_prompts_json = Column(Text)
    proposed_copies_json = Column(Text)
    vector_pattern_id = Column(String)
    compliance_score = Column(Integer)
    created_at = Column(DateTime, default=utcnow)
    resolved_at = Column(DateTime)
    execution_notes = Column(Text)

    campaign = relationship("Campaign", back_populates="swap_proposals")


class SocialPost(Base):
    """Publicaciones orgánicas generadas y programadas/publicadas con IA en Facebook/Instagram."""
    __tablename__ = "social_posts"

    id = Column(String, primary_key=True)
    client_id = Column(String, ForeignKey("clients.id"), nullable=False, index=True)
    platform = Column(String, default="FACEBOOK")        # FACEBOOK | INSTAGRAM | BOTH
    page_id = Column(String)
    topic = Column(String, nullable=False)
    content_pillar = Column(String)
    hook = Column(String)
    caption = Column(Text, nullable=False)
    hashtags_json = Column(Text)
    cta = Column(String)
    image_prompt = Column(Text)
    image_b64 = Column(Text)
    suggested_schedule = Column(String)
    status = Column(String, default="DRAFT")             # DRAFT | SCHEDULED | PUBLISHED | FAILED
    scheduled_for = Column(DateTime)
    published_at = Column(DateTime)
    meta_post_id = Column(String)
    compliance_score = Column(Integer)
    error_message = Column(Text)
    created_at = Column(DateTime, default=utcnow)

    client = relationship("Client", back_populates="social_posts")


# ---------------------------------------------------------------------------
# Helpers de sesión y migración ligera
# ---------------------------------------------------------------------------

def get_db() -> Generator[Session, None, None]:
    """Generador de sesión DB para inyección de dependencias en FastAPI."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _migrate_missing_columns() -> None:
    """
    Añade columnas nuevas de v3 en tablas existentes (SQLite/PostgreSQL)
    sin destruir datos previos de v2.
    """
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())

    migrations: dict[str, dict[str, str]] = {
        "clients": {
            "password_hash": "VARCHAR",
            "role": "VARCHAR DEFAULT 'CLIENT'",
            "whatsapp_number": "VARCHAR",
            "meta_page_id": "VARCHAR",
            "meta_instagram_id": "VARCHAR",
            "avg_ticket_usd": "FLOAT",
            "target_cpl_usd": "FLOAT",
        },
        "campaigns": {
            "platform_ad_set_id": "VARCHAR",
            "platform_ad_id": "VARCHAR",
            "platform_creative_id": "VARCHAR",
            "kpi_mode": "VARCHAR DEFAULT 'LEAD_GEN'",
            "target_cpl_usd": "FLOAT",
            "target_roas": "FLOAT",
            "cpc_usd": "FLOAT",
            "cpl_usd": "FLOAT",
            "frequency": "FLOAT",
            "conversions_value_usd": "FLOAT DEFAULT 0.0",
            "compliance_score": "INTEGER",
            "promoted_to_vectordb": "BOOLEAN DEFAULT FALSE",
            "updated_at": "TIMESTAMP",
        },
    }

    with engine.begin() as conn:
        for table, columns in migrations.items():
            if table not in table_names:
                continue
            existing = {col["name"] for col in inspector.get_columns(table)}
            for col_name, col_type in columns.items():
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type}"))
                    logger.info("Migración DB: columna %s.%s agregada.", table, col_name)


def create_tables() -> None:
    """Crea todas las tablas en la DB y aplica migraciones aditivas. Idempotente."""
    Base.metadata.create_all(bind=engine)
    _migrate_missing_columns()
    logger.info("Tablas creadas/verificadas en: %s", DATABASE_URL)


# ---------------------------------------------------------------------------
# CRUD helpers
# ---------------------------------------------------------------------------

def get_client_by_google_id(db: Session, google_id: str) -> Optional[Client]:
    return db.query(Client).filter(Client.google_id == google_id).first()


def get_client_by_email(db: Session, email: str) -> Optional[Client]:
    return db.query(Client).filter(Client.email == email).first()


def get_client_ad_account(
    db: Session,
    client_id: str,
    platform: str,
    require_verified: bool = True,
) -> Optional[AdAccount]:
    """Retorna la cuenta publicitaria del cliente para una plataforma específica."""
    query = db.query(AdAccount).filter(
        AdAccount.client_id == client_id,
        AdAccount.platform == platform,
    )
    if require_verified:
        query = query.filter(AdAccount.is_verified.is_(True))
    return query.first()


def get_active_campaigns(db: Session, client_id: Optional[str] = None) -> list[Campaign]:
    """Retorna campañas activas (de un cliente o de toda la agencia si client_id es None)."""
    query = db.query(Campaign).filter(Campaign.status == "ACTIVE")
    if client_id:
        query = query.filter(Campaign.client_id == client_id)
    return query.all()
