"""
modules/kpi_forecaster.py
AdQuantum v3 — Simulador Financiero de KPIs 100% Meta Ads (Feed + Reels/Stories).

Calcula proyecciones ejecutivas a 30 días (Conservador / Esperado / Optimista)
calibradas con benchmarks MX/LATAM para Virtuoso Growth Marketing.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

from modules.config import get_niche_benchmark, normalize_niche


class PlacementAllocation(BaseModel):
    placement: str                  # "META_FEED" | "META_REELS_STORIES"
    aspect_ratios: list[str]
    daily_budget_usd: float
    monthly_budget_usd: float
    share_pct: float
    estimated_impressions: int
    estimated_clicks: int
    estimated_leads: int
    projected_cpl_usd: float
    projected_ctr_pct: float


class ScenarioProjection(BaseModel):
    scenario: str                   # "CONSERVATIVE" | "EXPECTED" | "OPTIMISTIC"
    monthly_spend_usd: float
    estimated_impressions: int
    estimated_clicks: int
    estimated_leads: int
    projected_cpl_usd: float
    estimated_customers: int
    estimated_revenue_usd: float
    projected_roas: float


class KPIForecast(BaseModel):
    niche: str
    niche_display: str
    kpi_mode: str                   # "LEAD_GEN" | "ROAS"
    platform_strategy: str = "META_ADS"
    budget_daily_usd: float
    budget_monthly_usd: float
    avg_ticket_usd: float
    close_rate_pct: float
    placement_allocations: list[PlacementAllocation]
    scenarios: list[ScenarioProjection]
    executive_summary: str


def forecast_campaign_kpis(
    niche: Optional[str],
    budget_daily_usd: float,
    avg_ticket_usd: Optional[float] = None,
    close_rate: Optional[float] = None,
    days: int = 30,
) -> KPIForecast:
    """Genera una proyección financiera y de adquisición 100% Meta Ads por ubicación y escenario."""
    canonical_niche = normalize_niche(niche)
    bm = get_niche_benchmark(canonical_niche)

    safe_daily = max(float(budget_daily_usd), 1.0)
    monthly_budget = round(safe_daily * days, 2)
    ticket = float(avg_ticket_usd) if avg_ticket_usd and avg_ticket_usd > 0 else bm.avg_ticket_usd
    closing = float(close_rate) if close_rate and 0 < close_rate <= 1 else bm.default_close_rate

    feed_share = bm.recommended_feed_split
    reels_share = round(1.0 - feed_share, 2)

    allocations: list[PlacementAllocation] = []

    # Feed Facebook + Instagram (1:1 y 4:5)
    f_daily = round(safe_daily * feed_share, 2)
    f_monthly = round(f_daily * days, 2)
    f_impr = int((f_monthly / bm.meta_cpm_usd) * 1000)
    f_clicks = int(f_impr * (bm.meta_ctr_pct / 100.0))
    f_leads = max(1, int(round(f_monthly / bm.meta_cpl_usd)))
    allocations.append(
        PlacementAllocation(
            placement="META_FEED",
            aspect_ratios=["1:1", "4:5"],
            daily_budget_usd=f_daily,
            monthly_budget_usd=f_monthly,
            share_pct=round(feed_share * 100, 1),
            estimated_impressions=f_impr,
            estimated_clicks=f_clicks,
            estimated_leads=f_leads,
            projected_cpl_usd=round(f_monthly / f_leads, 2),
            projected_ctr_pct=bm.meta_ctr_pct,
        )
    )

    # Reels & Stories (9:16 — CPM ligeramente menor, mayor alcance)
    r_daily = round(safe_daily * reels_share, 2)
    r_monthly = round(r_daily * days, 2)
    r_cpm = round(bm.meta_cpm_usd * 0.90, 2)
    r_ctr = round(bm.meta_ctr_pct * 1.05, 2)
    r_cpl_target = round(bm.meta_cpl_usd * 0.95, 2)
    r_impr = int((r_monthly / r_cpm) * 1000)
    r_clicks = int(r_impr * (r_ctr / 100.0))
    r_leads = max(1, int(round(r_monthly / r_cpl_target)))
    allocations.append(
        PlacementAllocation(
            placement="META_REELS_STORIES",
            aspect_ratios=["9:16"],
            daily_budget_usd=r_daily,
            monthly_budget_usd=r_monthly,
            share_pct=round(reels_share * 100, 1),
            estimated_impressions=r_impr,
            estimated_clicks=r_clicks,
            estimated_leads=r_leads,
            projected_cpl_usd=round(r_monthly / r_leads, 2),
            projected_ctr_pct=r_ctr,
        )
    )

    base_impr = sum(a.estimated_impressions for a in allocations)
    base_clicks = sum(a.estimated_clicks for a in allocations)
    base_leads = max(1, sum(a.estimated_leads for a in allocations))

    scenarios: list[ScenarioProjection] = []
    for label, mult in [("CONSERVATIVE", 0.72), ("EXPECTED", 1.0), ("OPTIMISTIC", 1.32)]:
        s_leads = max(1, int(round(base_leads * mult)))
        s_customers = max(1, int(round(s_leads * closing))) if s_leads * closing >= 0.6 else 0
        s_revenue = round(s_customers * ticket, 2)
        s_roas = round(s_revenue / monthly_budget, 2) if monthly_budget > 0 else 0.0
        scenarios.append(
            ScenarioProjection(
                scenario=label,
                monthly_spend_usd=monthly_budget,
                estimated_impressions=int(round(base_impr * (0.85 if mult < 1 else 1.0 if mult == 1 else 1.15))),
                estimated_clicks=int(round(base_clicks * mult)),
                estimated_leads=s_leads,
                projected_cpl_usd=round(monthly_budget / s_leads, 2),
                estimated_customers=s_customers,
                estimated_revenue_usd=s_revenue,
                projected_roas=s_roas,
            )
        )

    expected = scenarios[1]
    summary = (
        f"Con ${safe_daily:.0f} USD/día (${monthly_budget:,.0f} USD/{days}d) en Meta Ads para {bm.display_name}, "
        f"se proyectan ~{expected.estimated_leads} leads/mes (CPL estimado ${expected.projected_cpl_usd:.2f} USD), "
        f"~{expected.estimated_customers} cierres y un ROAS esperado de {expected.projected_roas:.2f}x."
    )

    return KPIForecast(
        niche=canonical_niche,
        niche_display=bm.display_name,
        kpi_mode=bm.default_kpi_mode,
        platform_strategy="META_ADS",
        budget_daily_usd=safe_daily,
        budget_monthly_usd=monthly_budget,
        avg_ticket_usd=ticket,
        close_rate_pct=round(closing * 100, 1),
        placement_allocations=allocations,
        scenarios=scenarios,
        executive_summary=summary,
    )
