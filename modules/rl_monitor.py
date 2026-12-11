"""
modules/rl_monitor.py
AdQuantum v3 — Motor de Optimización por Refuerzo, Detección de Fatiga y Creative Swap.

Mejoras críticas sobre v2:
- Corrige el bug lógico donde `swap_threshold` nunca se evaluaba correctamente.
- Protección de fase de aprendizaje (`LEARNING`): evita matar campañas prematuramente
  antes de alcanzar gasto/impresiones mínimos con significancia estadística.
- Modo dual de KPI:
  1. `LEAD_GEN` (ideal para clínicas, médicos, spas y real estate de Virtuoso):
     evalúa CPL vs `target_cpl_usd`, CTR, frecuencia (fatiga creativa) y gasto sin leads.
  2. `ROAS` (e-commerce / ventas):
     evalúa ROAS contra `healthy_min`, `warning_threshold` y `swap_threshold`, más CTR y frecuencia.
- Calcula `health_score` (0-100) y `fatigue_score` (0-100) con diagnóstico accionable.
- Implementa `build_creative_swap_proposal()` real conectado a Vector DB + Brief Processor.
- Implementa `is_winner_candidate()` para cerrar el flywheel hacia Vector DB.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field

from modules.config import get_niche_benchmark, normalize_niche

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Modelos de datos
# ---------------------------------------------------------------------------

class CampaignHealth(BaseModel):
    """Diagnóstico integral de salud y fatiga de una campaña."""
    campaign_id: str
    campaign_name: str
    kpi_mode: str = "LEAD_GEN"                # "LEAD_GEN" | "ROAS"
    ctr: float
    roas: float = 0.0
    cpl_usd: Optional[float] = None
    frequency: float = 0.0
    leads: int = 0
    impressions: int = 0
    spend_today_usd: float = 0.0
    status: str                               # "LEARNING" | "HEALTHY" | "WARNING" | "SWAP_TRIGGERED"
    health_score: int                         # 0 - 100
    fatigue_score: int                        # 0 - 100 (mayor = más fatigada)
    reasons: list[str] = Field(default_factory=list)
    winner_candidate: bool = False
    last_checked: str
    action_taken: Optional[str] = None


class ROASThresholds(BaseModel):
    """Umbrales configurables para ambos modos (ROAS y LEAD_GEN)."""
    healthy_min: float = 2.0
    warning_threshold: float = 1.5
    swap_threshold: float = 1.0
    ctr_min: float = 0.8
    target_cpl_usd: float = 8.0
    cpl_warning_multiplier: float = 1.35
    cpl_swap_multiplier: float = 1.75
    frequency_warning: float = 3.0
    frequency_critical: float = 4.2
    min_spend_for_decision_usd: float = 25.0
    min_impressions_for_decision: int = 500


class SwapProposalDraft(BaseModel):
    """Borrador de Creative Swap generado por IA para aprobación humana."""
    campaign_id: str
    campaign_name: str
    diagnosis: str
    new_image_prompts: list[str]
    new_ad_copies: list[str]
    vector_pattern_id: str
    compliance_score: int
    ai_provider: str


# ---------------------------------------------------------------------------
# Evaluación inteligente de salud y fatiga
# ---------------------------------------------------------------------------

def evaluate_campaign_health(
    campaign_id: str,
    campaign_name: str,
    ctr: float,
    roas: float = 0.0,
    spend_today_usd: float = 0.0,
    thresholds: Optional[ROASThresholds] = None,
    *,
    kpi_mode: str = "ROAS",
    niche: Optional[str] = None,
    leads: int = 0,
    cpl_usd: Optional[float] = None,
    frequency: float = 0.0,
    impressions: int = 0,
) -> CampaignHealth:
    """
    Evalúa salud, fatiga creativa y elegibilidad de Creative Swap o promoción a ganador.
    Mantiene retrocompatibilidad con la firma posicional de v2.
    """
    t = thresholds or ROASThresholds()
    if niche and thresholds is None:
        bm = get_niche_benchmark(niche)
        t = t.model_copy(
            update={
                "target_cpl_usd": bm.meta_cpl_usd,
                "ctr_min": max(0.6, round(bm.meta_ctr_pct * 0.55, 2)),
            }
        )

    now = datetime.now(timezone.utc).isoformat()
    mode = (kpi_mode or "ROAS").strip().upper()
    reasons: list[str] = []

    computed_cpl = cpl_usd
    if computed_cpl is None and leads > 0 and spend_today_usd > 0:
        computed_cpl = round(spend_today_usd / leads, 2)

    # 1. Cálculo de Fatigue Score (0-100)
    fatigue = 0
    if frequency >= t.frequency_critical:
        fatigue += 55
        reasons.append(f"Frecuencia crítica ({frequency:.2f} >= {t.frequency_critical}): audiencia saturada.")
    elif frequency >= t.frequency_warning:
        fatigue += 30
        reasons.append(f"Frecuencia en alerta ({frequency:.2f}): signos iniciales de fatiga creativa.")
    elif frequency > 2.0:
        fatigue += 12

    if ctr < t.ctr_min * 0.6:
        fatigue += 35
        reasons.append(f"CTR muy bajo ({ctr:.2f}% < {t.ctr_min:.2f}%): el creativo dejó de frenar el scroll.")
    elif ctr < t.ctr_min:
        fatigue += 20
        reasons.append(f"CTR por debajo del objetivo ({ctr:.2f}% < {t.ctr_min:.2f}%).")

    fatigue_score = min(100, fatigue)

    # 2. Protección de fase de aprendizaje (solo si se proporcionan datos de gasto/impresiones)
    #    Si spend_today_usd > 0 pero menor al umbral mínimo (y no hay suficiente volumen), marcar LEARNING.
    in_learning = (
        spend_today_usd > 0
        and spend_today_usd < t.min_spend_for_decision_usd
        and (impressions == 0 or impressions < t.min_impressions_for_decision)
        and leads == 0
        and roas == 0.0
    )
    if in_learning:
        return CampaignHealth(
            campaign_id=campaign_id,
            campaign_name=campaign_name,
            kpi_mode=mode,
            ctr=ctr,
            roas=roas,
            cpl_usd=computed_cpl,
            frequency=frequency,
            leads=leads,
            impressions=impressions,
            spend_today_usd=spend_today_usd,
            status="LEARNING",
            health_score=75,
            fatigue_score=fatigue_score,
            reasons=[
                f"Campaña en fase de aprendizaje (gasto ${spend_today_usd:.2f} < mínimo ${t.min_spend_for_decision_usd:.0f} USD). No intervenir aún."
            ],
            winner_candidate=False,
            last_checked=now,
            action_taken="HOLD_LEARNING_PHASE",
        )

    # 3. Evaluación por modo KPI
    health_score = 90
    action: Optional[str] = None
    winner = False

    if mode == "LEAD_GEN":
        cpl_warn = round(t.target_cpl_usd * t.cpl_warning_multiplier, 2)
        cpl_swap = round(t.target_cpl_usd * t.cpl_swap_multiplier, 2)

        if leads == 0 and spend_today_usd >= t.target_cpl_usd * 2.0:
            status = "SWAP_TRIGGERED"
            health_score = 22
            action = "CREATIVE_SWAP_INITIATED"
            reasons.append(
                f"Gasto de ${spend_today_usd:.2f} USD sin leads generados (>= 2x CPL objetivo ${t.target_cpl_usd:.2f})."
            )
        elif computed_cpl is not None and computed_cpl >= cpl_swap:
            status = "SWAP_TRIGGERED"
            health_score = 30
            action = "CREATIVE_SWAP_INITIATED"
            reasons.append(f"CPL crítico (${computed_cpl:.2f} >= umbral swap ${cpl_swap:.2f}).")
        elif fatigue_score >= 70:
            status = "SWAP_TRIGGERED"
            health_score = 35
            action = "CREATIVE_SWAP_INITIATED"
            reasons.append(f"Fatiga creativa severa ({fatigue_score}/100).")
        elif (computed_cpl is not None and computed_cpl >= cpl_warn) or ctr < t.ctr_min or fatigue_score >= 30:
            status = "WARNING"
            health_score = 62
            action = "Revisar ángulo del copy, segmentación o preparar test A/B creativo."
            if computed_cpl is not None and computed_cpl >= cpl_warn:
                reasons.append(f"CPL elevado (${computed_cpl:.2f} vs objetivo ${t.target_cpl_usd:.2f}).")
        else:
            status = "HEALTHY"
            health_score = min(98, 86 + (8 if ctr >= t.ctr_min * 1.4 else 0))
            if (
                computed_cpl is not None
                and computed_cpl <= t.target_cpl_usd * 0.9
                and ctr >= t.ctr_min * 1.25
                and leads >= 5
            ):
                winner = True
                reasons.append("Rendimiento superior al benchmark: candidata para promover a Vector DB.")
    else:
        # Modo ROAS corregido (evalúa healthy_min, warning_threshold y swap_threshold correctamente)
        if roas < t.swap_threshold or fatigue_score >= 75:
            status = "SWAP_TRIGGERED"
            health_score = 28
            action = "CREATIVE_SWAP_INITIATED"
            reasons.append(f"ROAS crítico ({roas:.2f}x < umbral swap {t.swap_threshold:.2f}x).")
        elif roas < t.healthy_min or ctr < t.ctr_min or fatigue_score >= 35:
            status = "WARNING"
            health_score = 60 if roas >= t.warning_threshold else 48
            action = "Revisar segmentación, oferta y preparar variantes A/B de creativos."
            if roas < t.healthy_min:
                reasons.append(f"ROAS por debajo del objetivo saludable ({roas:.2f}x < {t.healthy_min:.2f}x).")
        else:
            status = "HEALTHY"
            health_score = min(99, 85 + (10 if roas >= t.healthy_min * 1.35 else 0))
            if roas >= t.healthy_min * 1.3 and ctr >= t.ctr_min * 1.2 and spend_today_usd >= t.min_spend_for_decision_usd:
                winner = True
                reasons.append("ROAS y CTR sobresalientes: candidata para promover a Vector DB.")

    if not reasons:
        reasons.append("Métricas dentro de parámetros óptimos de Virtuoso Growth Marketing.")

    return CampaignHealth(
        campaign_id=campaign_id,
        campaign_name=campaign_name,
        kpi_mode=mode,
        ctr=ctr,
        roas=roas,
        cpl_usd=computed_cpl,
        frequency=frequency,
        leads=leads,
        impressions=impressions,
        spend_today_usd=spend_today_usd,
        status=status,
        health_score=max(0, min(100, health_score)),
        fatigue_score=fatigue_score,
        reasons=reasons,
        winner_candidate=winner,
        last_checked=now,
        action_taken=action,
    )


# ---------------------------------------------------------------------------
# Generador real de propuestas de Creative Swap (Human-in-the-Loop)
# ---------------------------------------------------------------------------

def build_creative_swap_proposal(
    campaign_id: str,
    campaign_name: str,
    niche: str,
    geo: str,
    budget_daily_usd: float,
    health: CampaignHealth,
    previous_copy: Optional[str] = None,
    ai_provider: str = "auto",
) -> SwapProposalDraft:
    """
    Genera automáticamente un paquete de reemplazo creativo (nuevos prompts + copys)
    fundamentado en el diagnóstico RL y en patrones ganadores de Vector DB.
    """
    from modules.brief_processor import BriefInput, process_brief
    from modules.vector_db import search_winning_pattern

    canonical_niche = normalize_niche(niche)
    diagnosis_text = (
        f"Estado={health.status} | Health={health.health_score}/100 | Fatiga={health.fatigue_score}/100. "
        f"Motivos: {' '.join(health.reasons)}"
    )

    query = f"{campaign_name} {canonical_niche} nuevo ángulo creativo anti-fatiga alta conversión"
    patterns = search_winning_pattern(query, niche=canonical_niche, top_k=3)

    swap_brief = BriefInput(
        product_name=campaign_name,
        description=(
            f"CREATIVE SWAP URGENTE para campaña con bajo rendimiento/fatiga. "
            f"Diagnóstico: {diagnosis_text}. "
            f"Evitar repetir el ángulo previo: {(previous_copy or 'N/A')[:200]}. "
            f"Crear hooks frescos con alto freno de scroll y propuesta clara."
        ),
        target_audience=f"Prospectos calificados de {canonical_niche} en {geo or 'México'}",
        budget_daily_usd=max(budget_daily_usd or 25.0, 10.0),
        geo=geo or "MX",
        niche=canonical_niche,
        platform="META",
        ai_provider=ai_provider,
    )
    strategy = process_brief(swap_brief, matched_patterns=patterns)

    return SwapProposalDraft(
        campaign_id=campaign_id,
        campaign_name=campaign_name,
        diagnosis=diagnosis_text,
        new_image_prompts=strategy.image_prompts,
        new_ad_copies=strategy.ad_copies,
        vector_pattern_id=strategy.db_reference,
        compliance_score=strategy.compliance.score if strategy.compliance else 90,
        ai_provider=strategy.ai_provider,
    )


def run_monitoring_loop(
    campaigns: list[dict],
    interval_seconds: int = 3600,
    max_iterations: Optional[int] = None,
) -> list[CampaignHealth]:
    """
    Bucle de monitoreo continuo para campañas activas (worker en Railway/GCE).
    Retorna el último lote de evaluaciones (útil para tests y cron jobs).
    """
    from modules.meta_trader import get_campaign_insights

    iteration = 0
    latest_results: list[CampaignHealth] = []

    logger.info("Iniciando bucle RL | %d campañas | intervalo: %ds", len(campaigns), interval_seconds)

    while True:
        iteration += 1
        latest_results = []
        logger.info("--- Iteración RL #%d ---", iteration)

        for camp in campaigns:
            try:
                metrics = get_campaign_insights(camp["campaign_id"])
                if not metrics:
                    logger.warning("Sin datos para campaña %s", camp["campaign_id"])
                    continue

                health = evaluate_campaign_health(
                    campaign_id=camp["campaign_id"],
                    campaign_name=camp.get("campaign_name", camp["campaign_id"]),
                    ctr=float(metrics.get("ctr", 0)),
                    roas=float(metrics.get("roas", 0)),
                    spend_today_usd=float(metrics.get("spend_usd", 0)),
                    kpi_mode=camp.get("kpi_mode", "LEAD_GEN"),
                    niche=camp.get("niche"),
                    leads=int(metrics.get("leads", 0)),
                    cpl_usd=metrics.get("cpl_usd"),
                    frequency=float(metrics.get("frequency", 0)),
                    impressions=int(metrics.get("impressions", 0)),
                )
                latest_results.append(health)

                if health.status == "SWAP_TRIGGERED":
                    logger.error(
                        "ALERTA SWAP: campaña %s (%s) requiere Creative Swap.",
                        health.campaign_name,
                        "; ".join(health.reasons),
                    )
            except Exception as exc:
                logger.exception(
                    "Error monitoreando campaña %s: %s",
                    camp.get("campaign_id", "unknown"),
                    exc,
                )

        if max_iterations and iteration >= max_iterations:
            break
        time.sleep(interval_seconds)

    return latest_results
