"""
tests/test_adquantum_v3.py
Suite integral de pruebas unitarias e integración para AdQuantum v3.1 (Meta Ads Edition).
"""

from __future__ import annotations

import base64
import os
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from PIL import Image

os.environ["ENVIRONMENT"] = "development"
os.environ["VECTOR_DB_MODE"] = "memory"
os.environ["DATABASE_URL"] = "sqlite:///./test_adquantum_v3.db"
os.environ["VIRTUOSO_ADMIN_KEY"] = "virtuoso-test-admin-key-2026"
os.environ["JWT_SECRET_KEY"] = "test-super-secret-jwt-key-32-chars-minimum"


def test_niche_normalization_and_admin_key():
    from modules.config import normalize_niche, verify_admin_key

    assert normalize_niche("Dermatología") == "dermatología"
    assert normalize_niche("dermatologia") == "dermatología"
    assert normalize_niche("Clínica Dental / Muelas") == "odontología"
    assert normalize_niche("Cirugía de Rodilla") == "traumatología"
    assert normalize_niche("Bienes Raíces") == "real_estate"
    assert normalize_niche("desconocido") == "general"

    assert verify_admin_key("virtuoso-test-admin-key-2026") is True
    assert verify_admin_key("wrong-key") is False
    assert verify_admin_key("") is False
    assert verify_admin_key(None) is False


def test_oauth_csrf_state_and_session_jwt():
    from modules.auth.google_auth import (
        create_oauth_state,
        create_session_token,
        verify_oauth_state,
        verify_session_token,
    )

    state = create_oauth_state()
    assert verify_oauth_state(state) is True
    assert verify_oauth_state("invalid-state") is False
    assert verify_session_token(state) is None

    session_tok = create_session_token("client-123", "dra@clinica.mx")
    payload = verify_session_token(session_tok)
    assert payload is not None
    assert payload["sub"] == "client-123"
    assert verify_oauth_state(session_tok) is False


def test_compliance_blocks_risky_medical_ad():
    from modules.compliance import audit_campaign_compliance

    report = audit_campaign_compliance(
        niche="traumatología",
        ad_copies=[
            "¿Sufres de dolor de rodilla? Descubre nuestra cura definitiva 100% garantizada sin riesgos. Mira el antes y después."
        ],
        country="MX",
    )
    assert report.status == "BLOCKED"
    assert report.score < 50
    assert report.cofepris_required is True
    codes = {i.code for i in report.issues}
    assert "PROHIBITED_ABSOLUTE_CLAIM" in codes
    assert "META_PERSONAL_ATTRIBUTES_VIOLATION" in codes
    assert "BEFORE_AFTER_POLICY_RISK" in codes


def test_compliance_detects_housing_special_category():
    from modules.compliance import audit_campaign_compliance

    report = audit_campaign_compliance(
        niche="real_estate",
        ad_copies=["Preventa residencial de departamentos en Mazatlán con financiamiento directo."],
        country="MX",
    )
    assert "HOUSING" in report.special_ad_categories


def test_compliance_approves_clean_medical_copy():
    from modules.compliance import audit_campaign_compliance

    report = audit_campaign_compliance(
        niche="traumatología",
        ad_copies=[
            "Agenda tu valoración ortopédica en Hospital Alhma Mazatlán con especialista certificada. Céd. Prof. y Aviso de Publicidad COFEPRIS."
        ],
        country="MX",
    )
    assert report.status == "APPROVED"
    assert report.score >= 90


def test_kpi_forecaster_meta_placements_and_scenarios():
    from modules.kpi_forecaster import forecast_campaign_kpis

    fc = forecast_campaign_kpis("traumatología", budget_daily_usd=35)
    assert fc.platform_strategy == "META_ADS"
    assert len(fc.placement_allocations) == 2
    assert {p.placement for p in fc.placement_allocations} == {"META_FEED", "META_REELS_STORIES"}
    assert len(fc.scenarios) == 3
    cons, exp, opt = fc.scenarios
    assert cons.estimated_leads <= exp.estimated_leads <= opt.estimated_leads


def test_vector_db_deterministic_ids_and_winner_promotion():
    from modules.vector_db import (
        _deterministic_point_id,
        promote_winning_campaign_to_vectordb,
        search_winning_pattern,
        seed_database,
    )

    assert _deterministic_point_id("meta_trauma_001") == _deterministic_point_id("meta_trauma_001")
    seed_database()
    matches = search_winning_pattern("cirugía de rodilla ortopedista lesiones deportivas", niche="traumatología", top_k=2)
    assert len(matches) >= 1
    assert matches[0].pattern.niche == "traumatología"
    assert matches[0].pattern.platform == "META"

    winner = promote_winning_campaign_to_vectordb(
        campaign_id="camp-win-999",
        niche="traumatología",
        platform="META",
        ad_copy="Valoración ortopédica y lesiones deportivas en Mazatlán",
        visual_style="consultorio hospitalario moderno",
        ctr=2.4,
        cpl_usd=5.1,
    )
    assert winner.id.startswith("virtuoso_winner_")


def test_scraper_handles_string_lower_bounds():
    from modules.scraper import _estimate_ctr_score

    ad = {"impressions": {"lower_bound": "5000"}, "spend": {"lower_bound": "25"}, "_days_running": 45}
    score = _estimate_ctr_score(ad)
    assert 0.0 < score <= 10.0


def test_rl_monitor_learning_leadgen_and_roas_modes():
    from modules.rl_monitor import ROASThresholds, evaluate_campaign_health

    learning = evaluate_campaign_health(
        "c1", "Nueva Campaña", ctr=0.4, roas=0.0, spend_today_usd=10.0,
        kpi_mode="LEAD_GEN", leads=0, impressions=200,
    )
    assert learning.status == "LEARNING"

    healthy = evaluate_campaign_health(
        "c2", "Dra. Karla Rodilla", ctr=2.1, spend_today_usd=45.0,
        kpi_mode="LEAD_GEN", niche="traumatología", leads=10, cpl_usd=4.5, frequency=1.6, impressions=3000,
    )
    assert healthy.status == "HEALTHY"
    assert healthy.winner_candidate is True

    fatigued = evaluate_campaign_health(
        "c3", "Spa Fatigado", ctr=0.45, spend_today_usd=120.0,
        kpi_mode="LEAD_GEN", niche="spa", leads=5, cpl_usd=24.0, frequency=4.5, impressions=9000,
    )
    assert fatigued.status == "SWAP_TRIGGERED"
    assert fatigued.fatigue_score >= 70

    roas_warn = evaluate_campaign_health(
        "c4", "Ecom Warn", ctr=1.4, roas=1.25, spend_today_usd=100.0,
        thresholds=ROASThresholds(healthy_min=2.0, warning_threshold=1.5, swap_threshold=1.0),
        kpi_mode="ROAS",
    )
    assert roas_warn.status == "WARNING"


def test_meta_trader_no_env_mutation_and_special_category_targeting():
    from modules.meta_trader import AdSetConfig, create_ad_set

    captured = {}

    def fake_request(method, url, **kwargs):
        captured["url"] = url
        captured["json"] = kwargs.get("json_payload")
        return {"id": "adset_999"}

    with patch("modules.meta_trader._request_with_retry", side_effect=fake_request):
        ad_set_id = create_ad_set(
            AdSetConfig(
                campaign_id="camp_1",
                name="Test Housing",
                target_geo_country="CO",
                special_ad_categories=["HOUSING"],
                age_min=30,
                genders=[2],
            ),
            ad_account_id="123456",
        )
    assert ad_set_id == "adset_999"
    assert "/act_123456/adsets" in captured["url"]
    assert captured["json"]["targeting"]["geo_locations"]["countries"] == ["CO"]
    assert captured["json"]["targeting"]["age_min"] == 18
    assert "genders" not in captured["json"]["targeting"]


def test_creative_gen_uses_google_genai_interactions():
    from modules.creative_gen import generate_ad_image

    buf = BytesIO()
    Image.new("RGB", (16, 16), color=(20, 120, 220)).save(buf, format="PNG")
    ref_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    fake_client = MagicMock()
    fake_client.interactions.create.return_value = SimpleNamespace(
        output_image=SimpleNamespace(data=ref_b64, mime_type="image/jpeg")
    )

    with patch("modules.creative_gen._get_genai_client", return_value=fake_client):
        out = generate_ad_image(
            prompt="Minimalist orthopedic clinic ad",
            reference_image_b64=ref_b64,
            aspect_ratio="4:5",
            image_size="1K",
            provider="gemini",
        )

    assert out == ref_b64
    call_kwargs = fake_client.interactions.create.call_args.kwargs
    assert call_kwargs["model"] == "gemini-nano-banana-2.1"
    assert call_kwargs["response_format"]["aspect_ratio"] == "4:5"
    assert isinstance(call_kwargs["input"], list)
    assert call_kwargs["input"][1]["mime_type"] == "image/png"


def test_creative_gen_supports_openai_chatgpt_gpt_image_1():
    from modules.creative_gen import generate_ad_image

    buf = BytesIO()
    Image.new("RGB", (16, 16), color=(10, 40, 120)).save(buf, format="PNG")
    ref_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    fake_resp = MagicMock()
    fake_resp.status_code = 200
    fake_resp.json.return_value = {"data": [{"b64_json": ref_b64}]}

    with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test-openai"}):
        with patch("modules.creative_gen.requests.post", return_value=fake_resp) as mock_post:
            out_t2i = generate_ad_image(
                prompt="High converting orthopedic Meta ad",
                aspect_ratio="4:5",
                provider="openai",
            )
            assert out_t2i == ref_b64
            assert mock_post.call_args.args[0] == "https://api.openai.com/v1/images/generations"
            assert mock_post.call_args.kwargs["json"]["model"] == "gpt-image-1"
            assert mock_post.call_args.kwargs["json"]["size"] == "1024x1536"

            out_edit = generate_ad_image(
                prompt="Place doctor in modern clinic ad",
                reference_image_b64=ref_b64,
                aspect_ratio="1:1",
                provider="openai",
            )
            assert out_edit == ref_b64
            assert mock_post.call_args.args[0] == "https://api.openai.com/v1/images/edits"


def test_password_scrypt_hashing_and_verification():
    from modules.auth.password_auth import hash_password, verify_password

    hashed = hash_password("Virtuoso2026!")
    assert hashed.startswith("scrypt$")
    assert verify_password("Virtuoso2026!", hashed) is True
    assert verify_password("wrong-password", hashed) is False
    assert verify_password("", hashed) is False


def test_fastapi_meta_full_lifecycle():
    from fastapi.testclient import TestClient
    from main import app

    with TestClient(app) as client:
        assert client.get("/").status_code == 200
        # Navegador web (Accept: text/html) redirige a /app
        redir = client.get("/", headers={"Accept": "text/html"}, follow_redirects=False)
        assert redir.status_code == 307
        assert redir.headers["location"] == "/app"

        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["version"] == "3.4.0"
        assert h.json()["platform_focus"] == "META_ADS"
        assert client.get("/app").status_code == 200
        assert len(client.get("/api/niches").json()["niches"]) >= 10
        assert client.post("/api/campaigns/google/launch", json={}).status_code == 404

        # Registro real + login real con contraseña cifrada
        reg_user = client.post(
            "/auth/register",
            json={
                "email": "admin.test@virtuoso.com.mx",
                "password": "VirtuosoPassword2026!",
                "name": "Roberto Virtuoso",
                "business_name": "Virtuoso Growth Marketing",
                "niche": "traumatología",
                "city": "Mazatlán",
                "whatsapp_number": "5216692131648",
            },
        )
        assert reg_user.status_code == 200
        assert reg_user.json()["client"]["role"] == "ADMIN"

        # Correo duplicado -> 409
        dup_user = client.post(
            "/auth/register",
            json={
                "email": "admin.test@virtuoso.com.mx",
                "password": "VirtuosoPassword2026!",
                "name": "Duplicado",
            },
        )
        assert dup_user.status_code == 409

        # Contraseña incorrecta -> 401
        bad_login = client.post(
            "/auth/login",
            json={"email": "admin.test@virtuoso.com.mx", "password": "wrong-password"},
        )
        assert bad_login.status_code == 401

        # Login real válido -> 200
        good_login = client.post(
            "/auth/login",
            json={"email": "admin.test@virtuoso.com.mx", "password": "VirtuosoPassword2026!"},
        )
        assert good_login.status_code == 200
        token = good_login.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        me = client.get("/auth/me", headers=headers)
        assert me.status_code == 200
        client_id = me.json()["id"]

        onb = client.post(
            "/api/clients/onboarding",
            headers=headers,
            json={
                "niche": "traumatología",
                "business_name": "Dra. Karla Verdugo Mazatlán",
                "city": "Mazatlán",
                "country": "MX",
                "meta_ad_account_id": "987654321",
            },
        )
        assert onb.status_code == 200

        bad_admin = client.post(
            "/api/admin/verify-account",
            json={"client_id": client_id, "platform": "META", "admin_key": "bad"},
        )
        assert bad_admin.status_code == 403

        ok_admin = client.post(
            "/api/admin/verify-account",
            headers={"X-Admin-Key": "virtuoso-test-admin-key-2026"},
            json={"client_id": client_id, "platform": "META"},
        )
        assert ok_admin.status_code == 200

        brief_resp = client.post(
            "/api/brief/process",
            headers=headers,
            json={
                "product_name": "Valoración Ortopédica y Rodilla",
                "description": "Especialista en lesiones deportivas y cirugía articular en Hospital Alhma, Mazatlán.",
                "target_audience": "Adultos y deportistas de 30 a 65 años en Mazatlán",
                "budget_daily_usd": 35,
                "geo": "LOCAL: Mazatlán, Sinaloa",
                "ai_provider": "local",
            },
        )
        assert brief_resp.status_code == 200
        brief_data = brief_resp.json()
        assert brief_data["strategy"]["automated_campaign_setup"]["platform"] == "META_ADS"
        assert brief_data["strategy"]["db_reference"] in {"meta_trauma_001", "virtuoso_winner_camp-win-999"}
        assert brief_data["strategy"]["compliance"]["score"] > 0
        assert len(brief_data["strategy"]["kpi_forecast"]["scenarios"]) == 3

        reg = client.post(
            "/api/campaigns/register",
            headers=headers,
            json={"name": "Dra. Karla Rodilla Mazatlán", "budget_daily_usd": 35, "kpi_mode": "LEAD_GEN"},
        )
        assert reg.status_code == 200
        camp_id = reg.json()["adquantum_id"]

        m_resp = client.post(
            f"/api/campaigns/{camp_id}/metrics",
            headers=headers,
            json={
                "spend_total_usd": 110.0,
                "impressions": 8500,
                "clicks": 38,
                "leads": 4,
                "frequency": 4.4,
            },
        )
        assert m_resp.status_code == 200
        assert m_resp.json()["health"]["status"] == "SWAP_TRIGGERED"

        swap_prop = client.post(
            f"/api/campaigns/{camp_id}/swap/propose",
            headers=headers,
            json={"ai_provider": "local"},
        )
        assert swap_prop.status_code == 200
        prop_id = swap_prop.json()["proposal_id"]

        swap_ok = client.post(
            f"/api/campaigns/{camp_id}/swap/{prop_id}/resolve",
            headers=headers,
            json={"decision": "APPROVE", "selected_copy_index": 0},
        )
        assert swap_ok.status_code == 200
        assert swap_ok.json()["swap_count"] == 1

        swaps_list = client.get(f"/api/campaigns/{camp_id}/swaps", headers=headers)
        assert swaps_list.status_code == 200
        assert len(swaps_list.json()["proposals"]) == 1
        assert len(swaps_list.json()["logs"]) >= 2

        promo = client.post(f"/api/campaigns/{camp_id}/promote-winner", headers=headers)
        assert promo.status_code == 200

        overview = client.get("/api/agency/overview")
        assert overview.status_code == 200
        assert overview.json()["platform_focus"] == "META_ADS"

        # v3.4: 1-Prompt Auto-Brief + Meta Ads Library Spy + Auto-Targeting
        fake_meta_city = [{"key": "1535012", "name": "Mazatlán", "region": "Sinaloa"}]
        fake_ads_library = [
            {
                "id": "adlib_9001",
                "page_name": "Clínica Ortopédica del Pacífico",
                "ad_delivery_start_time": "2026-01-10T00:00:00+0000",
                "ad_snapshot_url": "https://www.facebook.com/ads/archive/render_ad/?id=9001",
                "ad_creative_bodies": ["Agenda tu valoración de rodilla y lesiones deportivas en Mazatlán."],
                "ad_creative_link_titles": ["Especialista en Rodilla Mazatlán"],
                "impressions": {"lower_bound": "15000"},
                "spend": {"lower_bound": "500"},
                "_days_running": 45,
            }
        ]
        with patch("modules.scraper.fetch_competitor_ads", return_value=fake_ads_library), patch(
            "modules.meta_trader.search_meta_cities", return_value=fake_meta_city
        ):
            auto_resp = client.post(
                "/api/brief/auto-generate",
                headers=headers,
                json={
                    "prompt": "Quiero publicitar consultas de rodilla y lesiones deportivas en Mazatlán para la Dra. Karla",
                    "budget_daily_usd": 30,
                    "ai_provider": "local",
                },
            )
            assert auto_resp.status_code == 200
            auto_data = auto_resp.json()
            assert auto_data["niche"] == "traumatología"
            assert auto_data["ads_library_source"] == "meta_ads_library"
            assert len(auto_data["competitor_ads"]) == 1
            assert auto_data["competitor_ads"][0]["page_name"] == "Clínica Ortopédica del Pacífico"
            assert auto_data["strategy"]["meta_targeting_plan"]["city_key"] == "1535012"
            assert auto_data["strategy"]["meta_targeting_plan"]["geo_radius_km"] >= 17

            spy_resp = client.post(
                "/api/intelligence/research",
                headers=headers,
                json={"query": "traumatólogo rodilla", "country": "MX"},
            )
            assert spy_resp.status_code == 200
            assert spy_resp.json()["source"] == "meta_ads_library"
            assert len(spy_resp.json()["competitor_ads"]) == 1

        # v3.4: Publicaciones Orgánicas IA + Guardar + Publicar en Facebook Page (mocked) + Borrar
        soc_gen = client.post(
            "/api/social/generate",
            headers=headers,
            json={
                "topic": "Prevención de lesiones de rodilla en corredores",
                "count": 3,
                "ai_provider": "local",
            },
        )
        assert soc_gen.status_code == 200
        posts = soc_gen.json()["posts"]
        assert len(posts) == 3
        first_post_id = posts[0]["id"]

        soc_list = client.get("/api/social/posts", headers=headers)
        assert soc_list.status_code == 200
        assert soc_list.json()["total"] == 3

        with patch(
            "modules.social_publisher.publish_to_facebook_page",
            return_value={"status": "PUBLISHED", "meta_post_id": "581025721767019_99999", "page_id": "581025721767019"},
        ):
            pub_resp = client.post(
                f"/api/social/posts/{first_post_id}/publish",
                headers=headers,
                json={"page_id": "581025721767019"},
            )
            assert pub_resp.status_code == 200
            assert pub_resp.json()["status"] == "PUBLISHED"
            assert pub_resp.json()["meta_post_id"] == "581025721767019_99999"

        del_resp = client.delete(f"/api/social/posts/{first_post_id}", headers=headers)
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted"] is True

    from modules.database import engine

    engine.dispose()
    if os.path.exists("test_adquantum_v3.db"):
        os.remove("test_adquantum_v3.db")
