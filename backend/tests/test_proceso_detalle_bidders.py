from datetime import date
from typing import Any

import httpx
import pytest

from tests.test_emergencia_procesos import FakeCromaGateway, _proc


@pytest.mark.asyncio
async def test_get_process_detail_returns_404_when_not_found() -> None:
    from govtech_api.main import create_app

    fake = FakeCromaGateway()
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        res = await client.get("/api/emergencia/procesos/secop_ii:CO1.REQ.99999999")

    assert res.status_code == 404


@pytest.mark.asyncio
async def test_get_process_detail_handles_sealed_bids_and_1_to_many_enriched_bidders() -> None:
    from govtech_api.main import create_app

    proc_sellado = _proc(
        "secop_ii:CO1.REQ.3001",
        notice_uid="CO1.NTC.3001",
        status="Publicado",
        bid_deadline="2026-12-20",
        unique_responding_providers=0,
    )
    proc_evaluacion = _proc(
        "secop_ii:CO1.REQ.3002",
        notice_uid="CO1.NTC.3002",
        name="CONSTRUCCIÓN Y REHABILITACIÓN DE ACUEDUCTO POR SISMO DEL 10 DE AGOSTO",
        unspsc_code="V1.47101500",
        status="Evaluación",
        bid_deadline="2026-12-01",
        unique_responding_providers=2,
    )

    bidders_3002: list[dict[str, Any]] = [
        {
            "id": "secop_ii:CO1.REQ.3002:900412889",
            "platform": "secop_ii",
            "process_id": "secop_ii:CO1.REQ.3002",
            "bidder": "CONSTRUCTORA Y AGUAS PACÍFICO S.A.S.",
            "bidder_document": "900412889",
            "bidder_document_type": "NIT",
            "score": None,
            "awarded": None,
            "contract_number": None,
            "published_date": "2026-11-20",
            "year": 2026,
        },
        {
            "id": "secop_ii:CO1.REQ.3002:901999310",
            "platform": "secop_ii",
            "process_id": "secop_ii:CO1.REQ.3002",
            "bidder": "SUMINISTROS EXPRESS CHOCÓ S.A.S.",
            "bidder_document": "901999310",
            "bidder_document_type": "NIT",
            "score": None,
            "awarded": None,
            "contract_number": None,
            "published_date": "2026-11-20",
            "year": 2026,
        },
    ]

    fake = FakeCromaGateway(
        process_records={
            "secop_ii:CO1.REQ.3001": proc_sellado,
            "secop_ii:CO1.REQ.3002": proc_evaluacion,
        },
        bidders_by_process={
            "CO1.NTC.3001": [],
            "CO1.NTC.3002": bidders_3002,
        },
        rues_by_nit={
            "900412889": {
                "found": True,
                "entity": {
                    "name": "CONSTRUCTORA Y AGUAS PACIFICO S.A.S.",
                    "registration_status": "ACTIVA",
                    "registration_date": "2018-03-14",
                    "primary_activity": "4290",
                    "related_parties": [{"document_number": "79100200", "role": "REPRESENTANTE LEGAL"}],
                },
            },
            "901999310": {
                "found": True,
                "entity": {
                    "name": "SUMINISTROS EXPRESS CHOCO S.A.S.",
                    "registration_status": "ACTIVA",
                    "registration_date": "2026-08-19",
                    "primary_activity": "7310",
                    "related_parties": [{"document_number": "10203040", "role": "REPRESENTANTE LEGAL"}],
                },
            },
        },
        secop_profiles={
            "900412889": {"found": True, "as_contractor": {"contracts": 14}},
            "901999310": {"found": False, "as_contractor": {"contracts": 0}},
        },
        secop_sanctions={
            "900412889": [],
            "901999310": [],
        },
        pep_by_doc={
            "79100200": {"found": False, "exposed_now": False, "related_to_exposed_now": False},
            "10203040": {"found": True, "exposed_now": False, "related_to_exposed_now": True},
        },
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        # Caso 1 -> 0 (sobres sellados)
        res_sellado = await client.get("/api/emergencia/procesos/secop_ii:CO1.REQ.3001")
        assert res_sellado.status_code == 200
        body_sellado = res_sellado.json()
        assert body_sellado["estado_sobres"] == "SOBRES_SELLADOS"
        assert body_sellado["bidders_total"] == 0
        assert body_sellado["bidders"] == []
        assert "2026-12-20" in (body_sellado["mensaje_sobres"] or "")

        # Caso 1 -> N (2 bidders enriquecidos con control previo)
        res_eval = await client.get("/api/emergencia/procesos/secop_ii:CO1.REQ.3002")
        assert res_eval.status_code == 200
        body_eval = res_eval.json()
        assert body_eval["estado_sobres"] == "OFERTAS_ABIERTAS"
        assert body_eval["bidders_total"] == 2

        by_nit = {b["documento_nit"]: b for b in body_eval["bidders"]}
        ok_bidder = by_nit["900412889"]
        assert ok_bidder["control_previo"]["veredicto"] == "PENDIENTE_REVISION_HUMANA"
        assert ok_bidder["control_previo"]["estado_fuentes"] == "VERIFICADA"
        assert ok_bidder["control_previo"]["creada_post_sismo"] is False
        assert ok_bidder["control_previo"]["ciiu_coherente_con_rubro"] is True
        assert ok_bidder["control_previo"]["contratos_previos_secop"] == 14
        assert any(
            "Régimen legal aplicable" in alerta
            for alerta in ok_bidder["control_previo"]["alertas"]
        )

        atipico = by_nit["901999310"]
        assert atipico["control_previo"]["veredicto"] == "PENDIENTE_REVISION_HUMANA"
        assert atipico["control_previo"]["creada_post_sismo"] is True
        assert atipico["control_previo"]["ciiu_coherente_con_rubro"] is False
        assert atipico["control_previo"]["es_pep_o_vinculado"] is True
        assert len(atipico["control_previo"]["alertas"]) >= 3


@pytest.mark.asyncio
async def test_supplier_alerts_and_ambiguous_source_data_never_create_hard_block_or_success() -> None:
    from govtech_api.main import create_app

    proc = _proc("secop_ii:CO1.REQ.6001", notice_uid="CO1.NTC.6001")
    bidder = {
        "id": "secop_ii:CO1.REQ.6001:900112233",
        "platform": "secop_ii",
        "process_id": "secop_ii:CO1.REQ.6001",
        "bidder": "PROVEEDOR PARA REVISIÓN",
        "bidder_document": "900112233",
        "bidder_document_type": "NIT",
        "score": None,
        "awarded": None,
        "contract_number": None,
        "published_date": "2026-11-25",
    }
    fake = FakeCromaGateway(
        process_records={"secop_ii:CO1.REQ.6001": proc},
        bidders_by_process={"CO1.NTC.6001": [bidder]},
        rues_by_nit={
            "900112233": {
                "found": True,
                "entity": {
                    "registration_status": "CANCELADA",
                    "registration_date": "2018-03-14",
                    "primary_activity": "4290",
                },
            }
        },
        secop_profiles={"900112233": {"found": True, "as_contractor": {"contracts": 0}}},
        secop_sanctions={
            "900112233": [{"status": "investigación", "provider_document": "900112233"}]
        },
        pep_by_doc={
            "900112233": {
                "found": True,
                "exposed_now": True,
                "related_to_exposed_now": False,
            }
        },
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get("/api/emergencia/procesos/secop_ii:CO1.REQ.6001")

    assert response.status_code == 200
    control = response.json()["bidders"][0]["control_previo"]
    assert control["veredicto"] == "PENDIENTE_REVISION_HUMANA"
    assert control["veredicto"] != "BLOQUEO_DURO"
    assert control["contratos_previos_secop"] == 0
    assert any("no prueba ausencia de experiencia" in alerta for alerta in control["alertas"])
    assert any("requieren revisión humana" in alerta for alerta in control["alertas"])
    assert any("no es bloqueo automático" in alerta for alerta in control["alertas"])


@pytest.mark.asyncio
async def test_malformed_success_shaped_external_results_are_pending() -> None:
    from govtech_api.main import create_app

    proc = _proc("secop_ii:CO1.REQ.7001", notice_uid="CO1.NTC.7001")
    bidder = {
        "id": "secop_ii:CO1.REQ.7001:900443322",
        "platform": "secop_ii",
        "process_id": "secop_ii:CO1.REQ.7001",
        "bidder": "PROVEEDOR CON RESPUESTAS INCOMPLETAS",
        "bidder_document": "900443322",
        "bidder_document_type": "NIT",
    }
    fake = FakeCromaGateway(
        process_records={"secop_ii:CO1.REQ.7001": proc},
        bidders_by_process={"CO1.NTC.7001": [bidder]},
        rues_by_nit={"900443322": {"entity": {"registration_status": "ACTIVA"}}},
        secop_profiles={"900443322": {"as_contractor": {"contracts": 3}}},
        secop_sanctions={"900443322": []},
        pep_by_doc={"900443322": {"exposed_now": False}},
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get("/api/emergencia/procesos/secop_ii:CO1.REQ.7001")

    control = response.json()["bidders"][0]["control_previo"]
    assert control["veredicto"] == "PENDIENTE_REVISION_HUMANA"
    assert control["estado_fuentes"] == "PENDIENTE_FALLA_FUENTE"
    resultados = {v["fuente"]: v["resultado"] for v in control["verificaciones"]}
    assert resultados["RUES"] == "FALLA_FUENTE"
    assert resultados["SECOP_PERFIL"] == "FALLA_FUENTE"
    assert resultados["PEP"] == "FALLA_FUENTE"
    assert all(v["detalle"] is None for v in control["verificaciones"])


@pytest.mark.asyncio
async def test_get_process_detail_keeps_bidder_pending_when_external_source_fails_per_adr_0004() -> None:
    from govtech_api.croma_gateway import CromaUpstreamError
    from govtech_api.main import create_app

    proc = _proc(
        "secop_ii:CO1.REQ.4001",
        notice_uid="CO1.NTC.4001",
        status="Evaluación",
    )
    bidders_4001: list[dict[str, Any]] = [
        {
            "id": "secop_ii:CO1.REQ.4001:900771205",
            "platform": "secop_ii",
            "process_id": "secop_ii:CO1.REQ.4001",
            "bidder": "INGENIERÍA RÍO SAN JUAN S.A.S.",
            "bidder_document": "900771205",
            "bidder_document_type": "NIT",
            "score": None,
            "awarded": None,
            "contract_number": None,
            "published_date": "2026-11-25",
            "year": 2026,
        },
        {
            "id": "secop_ii:CO1.REQ.4001:code:UT-CHOCO",
            "platform": "secop_ii",
            "process_id": "secop_ii:CO1.REQ.4001",
            "bidder": "UNIÓN TEMPORAL RECONSTRUCCIÓN CHOCÓ",
            "bidder_document": None,
            "bidder_document_type": None,
            "score": None,
            "awarded": None,
            "contract_number": None,
            "published_date": "2026-11-25",
            "year": 2026,
        },
    ]

    fake = FakeCromaGateway(
        process_records={"secop_ii:CO1.REQ.4001": proc},
        bidders_by_process={"CO1.NTC.4001": bidders_4001},
        rues_by_nit={
            "900771205": CromaUpstreamError(
                "/co/rues/entity-by-nit/v1",
                "rues_upstream timeout",
                status_code=502,
            )
        },
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        res = await client.get("/api/emergencia/procesos/secop_ii:CO1.REQ.4001")

    assert res.status_code == 200
    body = res.json()
    assert body["bidders_total"] == 2
    assert body["bidders_con_alertas"] == 2

    by_id = {b["id"]: b for b in body["bidders"]}
    caida = by_id["secop_ii:CO1.REQ.4001:900771205"]
    assert caida["control_previo"]["estado_fuentes"] == "PENDIENTE_FALLA_FUENTE"
    assert caida["control_previo"]["veredicto"] == "PENDIENTE_REVISION_HUMANA"

    # ADR-0004: cada verificación conserva método, fuente, fecha y resultado original
    verif_por_fuente = {v["fuente"]: v for v in caida["control_previo"]["verificaciones"]}
    assert verif_por_fuente["RUES"]["resultado"] == "FALLA_FUENTE"
    assert verif_por_fuente["RUES"]["metodo"] == "CROMA_API"
    assert verif_por_fuente["RUES"]["endpoint"] == "/co/rues/entity-by-nit/v1"
    assert verif_por_fuente["SECOP_PERFIL"]["resultado"] == "CONSULTADA"

    ut = by_id["secop_ii:CO1.REQ.4001:code:UT-CHOCO"]
    assert ut["control_previo"]["estado_fuentes"] == "SIN_DOCUMENTO_TRIBUTARIO"
    assert ut["control_previo"]["veredicto"] == "PENDIENTE_REVISION_HUMANA"


@pytest.mark.asyncio
async def test_bidder_is_never_validated_without_a_rues_match_or_when_rues_is_skipped() -> None:
    from govtech_api.main import create_app

    proc = _proc("secop_ii:CO1.REQ.5001", notice_uid="CO1.NTC.5001", status="Evaluación")
    bidders_5001: list[dict[str, Any]] = [
        {
            "id": "secop_ii:CO1.REQ.5001:900555666",
            "platform": "secop_ii",
            "process_id": "secop_ii:CO1.REQ.5001",
            "bidder": "PROVEEDOR SIN MATRÍCULA S.A.S.",
            "bidder_document": "900555666",
            "bidder_document_type": "NIT",
            "score": None,
            "awarded": None,
            "contract_number": None,
            "published_date": "2026-11-25",
            "year": 2026,
        }
    ]
    fake = FakeCromaGateway(
        process_records={"secop_ii:CO1.REQ.5001": proc},
        bidders_by_process={"CO1.NTC.5001": bidders_5001},
        # RUES responde found=False por defecto en el fake
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        res_no_match = await client.get("/api/emergencia/procesos/secop_ii:CO1.REQ.5001")
        res_sin_rues = await client.get(
            "/api/emergencia/procesos/secop_ii:CO1.REQ.5001",
            params={"incluir_rues_live": "false"},
        )

    sin_match = res_no_match.json()["bidders"][0]["control_previo"]
    assert sin_match["veredicto"] == "PENDIENTE_REVISION_HUMANA"

    sin_rues = res_sin_rues.json()["bidders"][0]["control_previo"]
    assert sin_rues["veredicto"] == "PENDIENTE_REVISION_HUMANA"
    assert sin_rues["estado_fuentes"] == "NO_CONSULTADA"

