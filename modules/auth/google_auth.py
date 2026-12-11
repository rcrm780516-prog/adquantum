"""
modules/auth/google_auth.py
AdQuantum v3 — Autenticación segura con Google OAuth 2.0 y JWT.
Incluye protección CSRF con state firmado (stateless, compatible con múltiples workers).
"""

from __future__ import annotations

import logging
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode

import httpx
import jwt
from dotenv import load_dotenv

from modules.config import get_jwt_secret

load_dotenv()
logger = logging.getLogger(__name__)

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


def _jwt_algorithm() -> str:
    return os.getenv("JWT_ALGORITHM", "HS256")


# ---------------------------------------------------------------------------
# OAuth CSRF State (stateless firmado)
# ---------------------------------------------------------------------------

def create_oauth_state() -> str:
    """Genera un token CSRF `state` firmado con expiración de 10 minutos."""
    now = datetime.now(timezone.utc)
    payload = {
        "purpose": "google_oauth_state",
        "nonce": secrets.token_urlsafe(16),
        "iat": now,
        "exp": now + timedelta(minutes=10),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=_jwt_algorithm())


def verify_oauth_state(state: Optional[str]) -> bool:
    """Valida el token CSRF `state` recibido en el callback de Google."""
    if not state:
        return False
    try:
        payload = jwt.decode(
            state,
            get_jwt_secret(),
            algorithms=[_jwt_algorithm()],
        )
        return payload.get("purpose") == "google_oauth_state"
    except jwt.InvalidTokenError as exc:
        logger.warning("OAuth state inválido o expirado: %s", exc)
        return False


# ---------------------------------------------------------------------------
# OAuth flow
# ---------------------------------------------------------------------------

def get_google_auth_url(state: Optional[str] = None) -> str:
    """
    Genera la URL de autorización de Google OAuth correctamente codificada.
    """
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "").strip()
    if not client_id or not redirect_uri:
        raise EnvironmentError(
            "GOOGLE_CLIENT_ID y GOOGLE_REDIRECT_URI son obligatorios para Google OAuth."
        )

    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "online",
        "prompt": "select_account",
        "state": state or create_oauth_state(),
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


async def exchange_code_for_token(code: str) -> dict:
    """Intercambia el código de autorización por tokens de Google."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": os.getenv("GOOGLE_CLIENT_ID"),
                "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
                "redirect_uri": os.getenv("GOOGLE_REDIRECT_URI"),
                "grant_type": "authorization_code",
                "code": code,
            },
        )
        response.raise_for_status()
        return response.json()


async def get_google_user_info(access_token: str) -> dict:
    """Obtiene el perfil del usuario desde Google."""
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        return response.json()


# ---------------------------------------------------------------------------
# JWT para sesiones de AdQuantum
# ---------------------------------------------------------------------------

def create_session_token(client_id: str, email: str) -> str:
    """Genera un JWT de sesión para el cliente autenticado."""
    expire_hours = int(os.getenv("JWT_EXPIRE_HOURS", "24"))
    now = datetime.now(timezone.utc)
    payload = {
        "sub": client_id,
        "email": email,
        "purpose": "session",
        "iat": now,
        "exp": now + timedelta(hours=expire_hours),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=_jwt_algorithm())


def verify_session_token(token: str) -> Optional[dict]:
    """Verifica y decodifica un JWT de sesión."""
    try:
        payload = jwt.decode(
            token,
            get_jwt_secret(),
            algorithms=[_jwt_algorithm()],
        )
        # Rechaza tokens creados para otro propósito (ej. oauth_state)
        if payload.get("purpose") not in {None, "session"}:
            return None
        return payload
    except jwt.ExpiredSignatureError:
        logger.warning("Token expirado.")
        return None
    except jwt.InvalidTokenError as exc:
        logger.warning("Token inválido: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Registro / login de cliente en DB
# ---------------------------------------------------------------------------

def upsert_client_from_google(db, user_info: dict):
    """
    Crea o actualiza el perfil del cliente a partir de los datos de Google.
    También reconcilia por email si el cliente existía previamente sin google_id.
    """
    from modules.database import Client, get_client_by_email, get_client_by_google_id, utcnow

    google_id = user_info.get("sub")
    email = (user_info.get("email") or "").strip().lower()
    if not email:
        raise ValueError("Google no devolvió un correo electrónico válido.")

    name = user_info.get("name") or email
    picture = user_info.get("picture")

    client = get_client_by_google_id(db, google_id) if google_id else None
    if not client:
        client = get_client_by_email(db, email)

    now = utcnow()
    if client:
        client.last_login = now
        if google_id and not client.google_id:
            client.google_id = google_id
        if picture:
            client.picture_url = picture
        if name and not client.name:
            client.name = name
        logger.info("Login existente: %s", email)
    else:
        client = Client(
            id=str(uuid.uuid4()),
            google_id=google_id,
            email=email,
            name=name,
            picture_url=picture,
            created_at=now,
            last_login=now,
        )
        db.add(client)
        logger.info("Nuevo cliente registrado: %s", email)

    db.commit()
    db.refresh(client)
    return client
