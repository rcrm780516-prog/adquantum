"""
modules/compliance.py
AdQuantum v3 — Motor de Cumplimiento Publicitario (COFEPRIS + Meta Ads).

Protege las cuentas publicitarias de Virtuoso Growth Marketing contra rechazos y bloqueos en Meta:
- Detecta Special Ad Categories obligatorias en Meta (HOUSING, CREDIT, EMPLOYMENT).
- Detecta violaciones de Atributos Personales de Meta ("¿Tienes sobrepeso?", "¿Sufres acné?").
- Audita promesas médicas prohibidas por COFEPRIS y políticas de salud en México/LATAM.
- Detecta riesgos de "antes y después" o resultados garantizados en copys y prompts visuales.
"""

from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field

from modules.config import get_niche_benchmark, normalize_niche


class ComplianceIssue(BaseModel):
    code: str
    severity: str               # "HIGH" | "MEDIUM" | "LOW"
    policy: str                 # "COFEPRIS" | "META_PERSONAL_ATTRIBUTES" | "META_SPECIAL_CATEGORY" | "META_HEALTH" | "META_EDITORIAL"
    field: str                  # "ad_copy" | "headline" | "image_prompt" | "campaign_setup"
    matched_text: str
    message: str
    suggestion: str


class ComplianceReport(BaseModel):
    status: str                 # "APPROVED" | "NEEDS_REVIEW" | "BLOCKED"
    score: int                  # 0 - 100
    niche: str
    special_ad_categories: list[str] = Field(default_factory=list)
    cofepris_required: bool = False
    issues: list[ComplianceIssue] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


# Patrones de alto riesgo regulatorio y de rechazo en plataformas
_MEDICAL_ABSOLUTE_CLAIMS: list[tuple[str, str, str]] = [
    (
        r"\b(cura\s+definitiva|curaci[oó]n\s+total|elimina\s+para\s+siempre|elimina\s+100%)\b",
        "Promesa de curación absoluta prohibida por COFEPRIS y políticas de salud de Meta/Google.",
        "Reemplazar por 'evaluación médica especializada' o 'tratamiento clínico personalizado'.",
    ),
    (
        r"\b(100%\s*garantizad[oa]s?|resultados?\s+garantizad[oa]s?|garant[ií]a\s+de\s+resultados?)\b",
        "Los resultados médicos/estéticos garantizados violan normativa COFEPRIS y políticas de anuncios.",
        "Usar 'resultados basados en valoración individual por especialista certificado'.",
    ),
    (
        r"\b(sin\s+riesgos?|cero\s+riesgos?|totalmente\s+indolor[oa]|sin\s+efectos\s+secundarios)\b",
        "Afirmar ausencia total de riesgos médicos conlleva sanción COFEPRIS y rechazo en Meta.",
        "Cambiar a 'procedimiento mínimamente invasivo bajo protocolo médico seguro'.",
    ),
    (
        r"\b(milagros[oa]|m[aá]gic[oa]|resultados?\s+inmediatos?\s+en\s+24\s*h)\b",
        "Lenguaje sensacionalista de resultados milagrosos rechazado por Meta y Google Ads.",
        "Enfocar en experiencia clínica, tecnología certificada y seguimiento médico.",
    ),
]

_META_PERSONAL_ATTRIBUTES: list[tuple[str, str, str]] = [
    (
        r"\b(¿?tienes\s+(acn[eé]|manchas|sobrepeso|dolor|calvicie|arrugas|diabetes|problemas)|¿?sufres\s+de)\b",
        "Meta prohíbe señalar directamente condiciones físicas o médicas del usuario (Personal Attributes).",
        "Reformular en tercera persona o enfoque positivo: 'Conoce opciones clínicas para el cuidado de la piel'.",
    ),
    (
        r"\b(tu\s+sobrepeso|tu\s+acn[eé]|tus\s+arrugas|tu\s+dolor\s+de|est[aá]s\s+cansad[oa]\s+de\s+tu\s+cuerpo)\b",
        "Alusión directa a inseguridades o estado de salud personal; alto riesgo de rechazo en Meta.",
        "Hablar de bienestar, movilidad o valoración médica sin señalar defectos del lector.",
    ),
]

_BEFORE_AFTER_PATTERNS: list[tuple[str, str, str]] = [
    (
        r"\b(antes\s+y\s+despu[eé]s|before\s*(and|&)\s*after|split[\s-]?screen\s+comparison)\b",
        "Meta rechaza frecuentemente anuncios de salud/estética con comparativas explícitas 'antes y después'.",
        "Mostrar entorno clínico confiable, especialista certificado o paciente satisfecho sin split antes/después.",
    ),
]

_HOUSING_SIGNALS = re.compile(
    r"\b(casa\s+en\s+venta|departamento|departamentos|bienes\s+ra[ií]ces|inmobiliari[oa]|"
    r"preventa\s+residencial|terreno|hipoteca|renta\s+de\s+casa|lotes\s+residenciales)\b",
    re.IGNORECASE,
)

_CREDIT_SIGNALS = re.compile(
    r"\b(pr[eé]stamo|cr[eé]dito\s+personal|financiamiento\s+inmediato|tarjeta\s+de\s+cr[eé]dito|tasa\s+de\s+inter[eé]s)\b",
    re.IGNORECASE,
)

_EMPLOYMENT_SIGNALS = re.compile(
    r"\b(vacante|estamos\s+contratando|bolsa\s+de\s+trabajo|empleo\s+inmediato)\b",
    re.IGNORECASE,
)

_COFEPRIS_MENTION = re.compile(
    r"\b(cofepris|c[eé]dula\s+profesional|aviso\s+de\s+publicidad|permiso\s+de\s+publicidad)\b",
    re.IGNORECASE,
)


def audit_campaign_compliance(
    niche: Optional[str],
    ad_copies: Optional[list[str]] = None,
    headlines: Optional[list[str]] = None,
    image_prompts: Optional[list[str]] = None,
    product_description: str = "",
    country: str = "MX",
) -> ComplianceReport:
    """
    Audita copys, títulos y prompts de una campaña contra COFEPRIS, Meta Ads y Google Ads.
    """
    canonical_niche = normalize_niche(niche)
    benchmark = get_niche_benchmark(canonical_niche)
    issues: list[ComplianceIssue] = []
    special_categories: list[str] = []

    copies = ad_copies or []
    heads = headlines or []
    prompts = image_prompts or []

    all_text = " ".join([product_description, *copies, *heads])

    # 1. Detección de Meta Special Ad Categories
    if benchmark.meta_special_category:
        special_categories.append(benchmark.meta_special_category)
    if _HOUSING_SIGNALS.search(all_text) and "HOUSING" not in special_categories:
        special_categories.append("HOUSING")
    if _CREDIT_SIGNALS.search(all_text) and "CREDIT" not in special_categories:
        special_categories.append("CREDIT")
    if _EMPLOYMENT_SIGNALS.search(all_text) and "EMPLOYMENT" not in special_categories:
        special_categories.append("EMPLOYMENT")

    if special_categories:
        issues.append(
            ComplianceIssue(
                code="META_SPECIAL_AD_CATEGORY_REQUIRED",
                severity="MEDIUM",
                policy="META_SPECIAL_CATEGORY",
                field="campaign_setup",
                matched_text=", ".join(special_categories),
                message=(
                    f"Meta exige declarar special_ad_categories={special_categories}. "
                    "Omitirlo provoca rechazo inmediato o restricción de la cuenta publicitaria."
                ),
                suggestion=(
                    "AdQuantum configurará automáticamente special_ad_categories y evitará "
                    "segmentación restringida por edad/género cuando aplique."
                ),
            )
        )

    # 2. Auditoría de copys y titulares
    text_fields: list[tuple[str, str]] = [
        ("ad_copy", text) for text in copies
    ] + [
        ("headline", text) for text in heads
    ]

    for field_name, text in text_fields:
        for pattern, msg, suggestion in _MEDICAL_ABSOLUTE_CLAIMS:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                issues.append(
                    ComplianceIssue(
                        code="PROHIBITED_ABSOLUTE_CLAIM",
                        severity="HIGH",
                        policy="COFEPRIS" if benchmark.requires_cofepris else "META_HEALTH",
                        field=field_name,
                        matched_text=m.group(0),
                        message=msg,
                        suggestion=suggestion,
                    )
                )

        for pattern, msg, suggestion in _META_PERSONAL_ATTRIBUTES:
            m = re.search(pattern, text, re.IGNORECASE)
            if m:
                issues.append(
                    ComplianceIssue(
                        code="META_PERSONAL_ATTRIBUTES_VIOLATION",
                        severity="HIGH",
                        policy="META_PERSONAL_ATTRIBUTES",
                        field=field_name,
                        matched_text=m.group(0),
                        message=msg,
                        suggestion=suggestion,
                    )
                )

        if benchmark.category in {"MEDICAL", "WELLNESS"}:
            for pattern, msg, suggestion in _BEFORE_AFTER_PATTERNS:
                m = re.search(pattern, text, re.IGNORECASE)
                if m:
                    issues.append(
                        ComplianceIssue(
                            code="BEFORE_AFTER_POLICY_RISK",
                            severity="MEDIUM",
                            policy="META_HEALTH",
                            field=field_name,
                            matched_text=m.group(0),
                            message=msg,
                            suggestion=suggestion,
                        )
                    )

        # Revisión de mayúsculas excesivas (Meta penaliza alcance y calidad editorial)
        alpha_chars = [c for c in text if c.isalpha()]
        if len(alpha_chars) >= 12:
            upper_ratio = sum(1 for c in alpha_chars if c.isupper()) / len(alpha_chars)
            if upper_ratio > 0.65:
                issues.append(
                    ComplianceIssue(
                        code="EXCESSIVE_CAPITALIZATION",
                        severity="LOW",
                        policy="META_EDITORIAL",
                        field=field_name,
                        matched_text=text[:40],
                        message="Uso excesivo de MAYÚSCULAS reduce la calidad percibida y puede penalizar entrega en Meta Ads.",
                        suggestion="Usar capitalización estándar (Sentence case o Title case moderado).",
                    )
                )

    # 3. Auditoría de prompts visuales
    for prompt in prompts:
        if benchmark.category in {"MEDICAL", "WELLNESS"}:
            for pattern, msg, suggestion in _BEFORE_AFTER_PATTERNS:
                m = re.search(pattern, prompt, re.IGNORECASE)
                if m:
                    issues.append(
                        ComplianceIssue(
                            code="VISUAL_BEFORE_AFTER_RISK",
                            severity="MEDIUM",
                            policy="META_HEALTH",
                            field="image_prompt",
                            matched_text=m.group(0),
                            message=msg,
                            suggestion=suggestion,
                        )
                    )

    # 4. Normativa COFEPRIS para México en nichos médicos
    cofepris_required = benchmark.requires_cofepris and country.strip().upper() == "MX"
    recommendations: list[str] = []

    if cofepris_required:
        recommendations.append(
            "Incluir Cédula Profesional del especialista y número de Aviso/Permiso de Publicidad COFEPRIS en el pie del anuncio o landing page."
        )
        if copies and not _COFEPRIS_MENTION.search(" ".join(copies)):
            issues.append(
                ComplianceIssue(
                    code="COFEPRIS_DISCLOSURE_MISSING",
                    severity="LOW",
                    policy="COFEPRIS",
                    field="ad_copy",
                    matched_text="Sin mención de Cédula/COFEPRIS",
                    message=(
                        "Campaña médica en México sin referencia visible a Cédula Profesional o Aviso de Publicidad COFEPRIS."
                    ),
                    suggestion="Agregar línea breve al final del copy: 'Consulta con especialista certificado. Céd. Prof. / Aviso COFEPRIS.'",
                )
            )

    if "HOUSING" in special_categories:
        recommendations.append(
            "En Meta Ads (Categoría Especial HOUSING), la segmentación geográfica requiere radio mínimo de 15 millas y edad abierta 18-65+."
        )

    if not issues:
        recommendations.append("Anuncios limpios frente a políticas de Meta Ads y normativa sanitaria COFEPRIS.")

    # Cálculo de score (0 - 100)
    penalty = 0
    high_count = 0
    medium_count = 0
    for issue in issues:
        if issue.severity == "HIGH":
            penalty += 28
            high_count += 1
        elif issue.severity == "MEDIUM":
            penalty += 12
            medium_count += 1
        else:
            penalty += 5

    score = max(0, min(100, 100 - penalty))

    if high_count >= 2 or score < 50:
        status = "BLOCKED"
    elif high_count == 1 or medium_count >= 1 or score < 85:
        status = "NEEDS_REVIEW"
    else:
        status = "APPROVED"

    return ComplianceReport(
        status=status,
        score=score,
        niche=canonical_niche,
        special_ad_categories=special_categories,
        cofepris_required=cofepris_required,
        issues=issues,
        recommendations=recommendations,
    )
