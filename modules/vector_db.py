"""
modules/vector_db.py
AdQuantum v3 — Motor de Inteligencia Competitiva Vectorial (Qdrant + Fallback Local).

Mejoras clave sobre v2:
- IDs determinísticos con UUIDv5 (elimina duplicados al reiniciar Python).
- Compatibilidad con qdrant-client moderno (query_points + Range) y legacy (search).
- Fallback automático y transparente a índice semántico local en memoria (TF-IDF + coseno)
  cuando Qdrant o sentence-transformers no están disponibles, evitando caídas 500.
- Normalización de nichos y flywheel de aprendizaje: promueve campañas ganadoras de clientes
  de Virtuoso de regreso a `market_intelligence`.
"""

from __future__ import annotations

import logging
import math
import os
import re
import uuid
from collections import Counter
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel

from modules.config import normalize_niche

load_dotenv()
logger = logging.getLogger(__name__)

COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "market_intelligence")
VECTOR_SIZE = 384  # all-MiniLM-L6-v2 output size

_encoder = None
_qdrant_client = None
_backend_mode: Optional[str] = None  # "qdrant_remote" | "qdrant_local" | "memory_fallback"


# ---------------------------------------------------------------------------
# Modelos de datos
# ---------------------------------------------------------------------------

class AdPattern(BaseModel):
    """Representa un anuncio ganador indexado en la base de inteligencia."""
    id: str
    niche: str
    platform: str             # "META" | "GOOGLE" | "TIKTOK"
    format: str               # "IMAGE" | "VIDEO" | "CAROUSEL" | "REEL"
    days_running: int
    description: str
    visual_style: str
    ctr_score: float          # Score estimado 0.0 - 10.0
    payload: Optional[dict] = None


class SearchResult(BaseModel):
    """Resultado de búsqueda de similitud."""
    pattern: AdPattern
    similarity_score: float


# ---------------------------------------------------------------------------
# Fallback local puro en Python (TF-IDF + similitud coseno)
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"[a-zA-ZáéíóúüñÁÉÍÓÚÜÑ0-9]+")


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "") if len(t) > 2]


class _LocalPatternStore:
    """Índice vectorial ligero sin dependencias externas para desarrollo y resiliencia."""

    def __init__(self) -> None:
        self._patterns: dict[str, AdPattern] = {}

    def upsert(self, pattern: AdPattern) -> None:
        self._patterns[pattern.id] = pattern

    def count(self) -> int:
        return len(self._patterns)

    def search(
        self,
        brief_text: str,
        niche: Optional[str] = None,
        top_k: int = 3,
        min_days_running: int = 30,
    ) -> list[SearchResult]:
        if not self._patterns:
            for p in SEED_PATTERNS:
                self.upsert(p)

        norm_niche = normalize_niche(niche) if niche else None
        candidates = [
            p for p in self._patterns.values()
            if p.days_running >= min_days_running
            and (not norm_niche or norm_niche == "general" or normalize_niche(p.niche) == norm_niche)
        ]
        # Si el filtro por nicho no devuelve nada, ampliar a todos los nichos
        if not candidates and norm_niche:
            candidates = [p for p in self._patterns.values() if p.days_running >= min_days_running]

        if not candidates:
            return []

        docs_tokens: list[list[str]] = []
        for p in candidates:
            doc_text = f"{p.niche} {p.platform} {p.format} {p.description} {p.visual_style}"
            docs_tokens.append(_tokenize(doc_text))

        # IDF sobre candidatos
        df: Counter[str] = Counter()
        for toks in docs_tokens:
            for tok in set(toks):
                df[tok] += 1
        n_docs = len(candidates)

        def _tfidf(toks: list[str]) -> dict[str, float]:
            tf = Counter(toks)
            total = max(len(toks), 1)
            return {
                t: (cnt / total) * (math.log((n_docs + 1) / (df.get(t, 0) + 1)) + 1.0)
                for t, cnt in tf.items()
            }

        query_vec = _tfidf(_tokenize(brief_text))

        scored: list[SearchResult] = []
        for p, toks in zip(candidates, docs_tokens):
            doc_vec = _tfidf(toks)
            dot = sum(query_vec.get(k, 0.0) * v for k, v in doc_vec.items())
            norm_q = math.sqrt(sum(v * v for v in query_vec.values()))
            norm_d = math.sqrt(sum(v * v for v in doc_vec.values()))
            cosine = (dot / (norm_q * norm_d)) if norm_q > 0 and norm_d > 0 else 0.0
            # Pequeño boost por calidad demostrada (ctr_score) y coincidencia de nicho
            niche_bonus = 0.15 if norm_niche and normalize_niche(p.niche) == norm_niche else 0.0
            score = min(0.99, round(cosine * 0.75 + (p.ctr_score / 10.0) * 0.15 + niche_bonus, 4))
            scored.append(SearchResult(pattern=p, similarity_score=score))

        scored.sort(key=lambda r: r.similarity_score, reverse=True)
        return scored[:top_k]


_local_store = _LocalPatternStore()


# ---------------------------------------------------------------------------
# Conexión a Qdrant y embeddings
# ---------------------------------------------------------------------------

def _deterministic_point_id(pattern_id: str) -> str:
    """Convierte cualquier string pattern_id en un UUIDv5 determinístico para Qdrant."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"adquantum:{pattern_id}"))


def _get_encoder():
    """Lazy-load del modelo de embeddings SentenceTransformer."""
    global _encoder
    if _encoder is None:
        from sentence_transformers import SentenceTransformer

        logger.info("Cargando modelo de embeddings all-MiniLM-L6-v2...")
        _encoder = SentenceTransformer("all-MiniLM-L6-v2")
    return _encoder


def _init_backend() -> str:
    """
    Resuelve el mejor backend disponible:
    1. Qdrant remoto (QDRANT_URL o QDRANT_HOST:QDRANT_PORT)
    2. Qdrant local en disco (si QDRANT_LOCAL_PATH está definido)
    3. Fallback local en memoria (_LocalPatternStore) — nunca falla.
    """
    global _qdrant_client, _backend_mode
    if _backend_mode is not None:
        return _backend_mode

    if os.getenv("VECTOR_DB_MODE", "").strip().lower() == "memory":
        _backend_mode = "memory_fallback"
        return _backend_mode

    try:
        from qdrant_client import QdrantClient

        qdrant_url = os.getenv("QDRANT_URL", "").strip()
        qdrant_api_key = os.getenv("QDRANT_API_KEY", "").strip() or None
        local_path = os.getenv("QDRANT_LOCAL_PATH", "").strip()

        if qdrant_url:
            client = QdrantClient(url=qdrant_url, api_key=qdrant_api_key, timeout=3.0)
            client.get_collections()
            _qdrant_client = client
            _backend_mode = "qdrant_remote"
            return _backend_mode

        host = os.getenv("QDRANT_HOST", "localhost")
        port = int(os.getenv("QDRANT_PORT", "6333"))
        try:
            client = QdrantClient(host=host, port=port, timeout=2.0)
            client.get_collections()
            _qdrant_client = client
            _backend_mode = "qdrant_remote"
            return _backend_mode
        except Exception:
            if local_path:
                client = QdrantClient(path=local_path)
                _qdrant_client = client
                _backend_mode = "qdrant_local"
                return _backend_mode
    except Exception as exc:
        logger.info("Qdrant no disponible (%s); activando motor vectorial local.", exc)

    _backend_mode = "memory_fallback"
    return _backend_mode


def get_vector_backend_status() -> dict:
    """Retorna el estado actual del motor de inteligencia vectorial."""
    mode = _init_backend()
    return {
        "backend": mode,
        "collection": COLLECTION_NAME,
        "local_patterns_loaded": _local_store.count(),
    }


def init_collection() -> None:
    """Crea la colección market_intelligence si no existe. Idempotente."""
    mode = _init_backend()
    if mode == "memory_fallback":
        if _local_store.count() == 0:
            for p in SEED_PATTERNS:
                _local_store.upsert(p)
        return

    from qdrant_client.models import Distance, VectorParams

    existing = [c.name for c in _qdrant_client.get_collections().collections]
    if COLLECTION_NAME not in existing:
        _qdrant_client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )
        logger.info("Colección Qdrant '%s' creada.", COLLECTION_NAME)


def index_ad_pattern(pattern: AdPattern) -> None:
    """Indexa un patrón de anuncio ganador en Qdrant (y siempre en el respaldo local)."""
    normalized = pattern.model_copy(update={"niche": normalize_niche(pattern.niche)})
    _local_store.upsert(normalized)

    mode = _init_backend()
    if mode == "memory_fallback":
        logger.info("Patrón indexado en memoria local: %s (niche: %s)", normalized.id, normalized.niche)
        return

    try:
        from qdrant_client.models import PointStruct

        init_collection()
        encoder = _get_encoder()
        text_for_embedding = (
            f"{normalized.niche} {normalized.platform} {normalized.format} "
            f"{normalized.description} {normalized.visual_style}"
        )
        vector = encoder.encode(text_for_embedding).tolist()

        point = PointStruct(
            id=_deterministic_point_id(normalized.id),
            vector=vector,
            payload={
                "id": normalized.id,
                "niche": normalized.niche,
                "platform": normalized.platform,
                "format": normalized.format,
                "days_running": normalized.days_running,
                "description": normalized.description,
                "visual_style": normalized.visual_style,
                "ctr_score": normalized.ctr_score,
                **(normalized.payload or {}),
            },
        )
        _qdrant_client.upsert(collection_name=COLLECTION_NAME, points=[point])
        logger.info("Patrón indexado en Qdrant: %s (niche: %s)", normalized.id, normalized.niche)
    except Exception as exc:
        logger.warning("Fallo al indexar en Qdrant (%s); patrón retenido en respaldo local.", exc)


def search_winning_pattern(
    brief_text: str,
    niche: Optional[str] = None,
    top_k: int = 3,
    min_days_running: int = 30,
) -> list[SearchResult]:
    """
    Busca los patrones ganadores más similares al brief del usuario.
    Si Qdrant no está activo o devuelve vacío, degrada con elegancia al índice local.
    """
    mode = _init_backend()
    norm_niche = normalize_niche(niche) if niche else None

    if mode != "memory_fallback":
        try:
            from qdrant_client.models import FieldCondition, Filter, MatchValue, Range

            encoder = _get_encoder()
            query_vector = encoder.encode(brief_text).tolist()

            must_conditions = [
                FieldCondition(key="days_running", range=Range(gte=min_days_running))
            ]
            if norm_niche and norm_niche != "general":
                must_conditions.append(
                    FieldCondition(key="niche", match=MatchValue(value=norm_niche))
                )
            query_filter = Filter(must=must_conditions)

            if hasattr(_qdrant_client, "query_points"):
                response = _qdrant_client.query_points(
                    collection_name=COLLECTION_NAME,
                    query=query_vector,
                    query_filter=query_filter,
                    limit=top_k,
                )
                hits = response.points
            else:
                hits = _qdrant_client.search(
                    collection_name=COLLECTION_NAME,
                    query_vector=query_vector,
                    query_filter=query_filter,
                    limit=top_k,
                )

            results: list[SearchResult] = []
            for hit in hits:
                p = hit.payload or {}
                results.append(
                    SearchResult(
                        pattern=AdPattern(
                            id=p.get("id", str(hit.id)),
                            niche=p.get("niche", ""),
                            platform=p.get("platform", "META"),
                            format=p.get("format", "IMAGE"),
                            days_running=int(p.get("days_running", 0)),
                            description=p.get("description", ""),
                            visual_style=p.get("visual_style", ""),
                            ctr_score=float(p.get("ctr_score", 0.0)),
                            payload=p,
                        ),
                        similarity_score=round(float(hit.score), 4),
                    )
                )
            if results:
                return results
        except Exception as exc:
            logger.warning("Búsqueda en Qdrant falló (%s); usando respaldo vectorial local.", exc)

    return _local_store.search(
        brief_text=brief_text,
        niche=norm_niche,
        top_k=top_k,
        min_days_running=min_days_running,
    )


def promote_winning_campaign_to_vectordb(
    campaign_id: str,
    niche: str,
    platform: str,
    ad_copy: str,
    visual_style: str,
    ctr: float,
    days_running: int = 30,
    roas: Optional[float] = None,
    cpl_usd: Optional[float] = None,
) -> AdPattern:
    """
    Cierra el bucle RL de Virtuoso: convierte una campaña ganadora real en un
    AdPattern indexado para futuras estrategias del mismo nicho.
    """
    ctr_score = min(10.0, max(5.0, round(ctr * 3.5, 1)))
    pattern = AdPattern(
        id=f"virtuoso_winner_{campaign_id[:12]}",
        niche=normalize_niche(niche),
        platform=platform.upper(),
        format="IMAGE",
        days_running=max(days_running, 30),
        description=ad_copy[:500],
        visual_style=visual_style[:300] or "Creativo ganador verificado por Virtuoso Growth Marketing",
        ctr_score=ctr_score,
        payload={
            "source": "virtuoso_rl_winner",
            "campaign_id": campaign_id,
            "real_ctr": ctr,
            "real_roas": roas,
            "real_cpl_usd": cpl_usd,
        },
    )
    index_ad_pattern(pattern)
    return pattern


# ---------------------------------------------------------------------------
# Patrones semilla curados para nichos reales de Virtuoso Growth Marketing
# ---------------------------------------------------------------------------

SEED_PATTERNS: list[AdPattern] = [
    AdPattern(
        id="meta_derm_001",
        niche="dermatología",
        platform="META",
        format="IMAGE",
        days_running=48,
        description="Valoración dermatológica con tecnología láser, enfoque en piel luminosa y cuidado clínico seguro con especialista certificado",
        visual_style="minimalista médico, fondo blanco y verde menta, luz difusa editorial, retrato de confianza",
        ctr_score=8.7,
    ),
    AdPattern(
        id="meta_dental_001",
        niche="odontología",
        platform="META",
        format="REEL",
        days_running=54,
        description="Extracción de muelas del juicio y diseño de sonrisa con cirugía guiada mínimamente invasiva y valoración digital",
        visual_style="clínica dental moderna, tonos blanco y azul marino, especialista sonriendo en consultorio impecable",
        ctr_score=8.9,
    ),
    AdPattern(
        id="meta_trauma_001",
        niche="traumatología",
        platform="META",
        format="IMAGE",
        days_running=61,
        description="Especialista en rodilla y lesiones deportivas: recuperación articular personalizada para volver a moverte sin limitaciones",
        visual_style="fotografía médica de autoridad, consultorio ortopédico iluminado, tonos azul acero y blanco limpio",
        ctr_score=8.5,
    ),
    AdPattern(
        id="meta_pediatric_001",
        niche="pediatría",
        platform="META",
        format="VIDEO",
        days_running=62,
        description="Pediatra cercano acompañando el crecimiento saludable de tus hijos, control del niño sano y orientación a padres",
        visual_style="cálido, tonos pastel, luz natural suave, fotografía documental empática",
        ctr_score=9.1,
    ),
    AdPattern(
        id="meta_orl_001",
        niche="otorrinolaringología",
        platform="META",
        format="IMAGE",
        days_running=42,
        description="Diagnóstico especializado en sinusitis, ronquido y salud auditiva con equipo endoscópico de alta precisión",
        visual_style="entorno clínico de precisión, tonos blanco y azul petróleo, autoridad médica",
        ctr_score=8.1,
    ),
    AdPattern(
        id="meta_uro_001",
        niche="urología",
        platform="META",
        format="IMAGE",
        days_running=39,
        description="Check-up urológico preventivo y cirugía de mínima invasión con privacidad, confianza y atención oportuna",
        visual_style="sobrio, elegante, azul marino y gris cálido, consulta médica profesional",
        ctr_score=7.9,
    ),
    AdPattern(
        id="meta_medgen_001",
        niche="medicina_general",
        platform="META",
        format="CAROUSEL",
        days_running=51,
        description="Check-up médico integral anual: prevención temprana, análisis completos e interpretación clara con tu médico",
        visual_style="limpio, cercano, luz matutina, paleta blanco y turquesa clínico",
        ctr_score=8.6,
    ),
    AdPattern(
        id="meta_spa_001",
        niche="spa",
        platform="META",
        format="CAROUSEL",
        days_running=55,
        description="Experiencia de bienestar integral, masajes terapéuticos y rituales faciales para desconectar del estrés",
        visual_style="orgánico, tierra y beige, velas cálidas, fotografía editorial de lujo zen",
        ctr_score=8.4,
    ),
    AdPattern(
        id="meta_realestate_001",
        niche="real_estate",
        platform="META",
        format="IMAGE",
        days_running=44,
        description="Preventa residencial en zona de alta plusvalía con amenidades premium, financiamiento directo y recorrido privado",
        visual_style="lujo moderno, blanco y dorado, fotografía arquitectónica en hora dorada",
        ctr_score=8.0,
    ),
    AdPattern(
        id="meta_ecommerce_001",
        niche="ecommerce",
        platform="META",
        format="REEL",
        days_running=47,
        description="Demostración directa del producto en uso real con prueba social, envío rápido y oferta de lanzamiento",
        visual_style="UGC editorial de alto contraste, iluminación de estudio limpia, producto protagonista",
        ctr_score=8.8,
    ),
]


def seed_database() -> None:
    """Carga los patrones curados en la Vector DB (y en el almacén local)."""
    init_collection()
    for pattern in SEED_PATTERNS:
        index_ad_pattern(pattern)
    logger.info("Seed completado: %d patrones cargados.", len(SEED_PATTERNS))
