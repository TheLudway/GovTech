from __future__ import annotations

import json
from datetime import date

import httpx
import pytest

from govtech_api.control_previo import ControlPrevioService
from govtech_api.control_previo_schemas import (
    ActorTipo,
    ContextoOperacionDTO,
    CrearPoliticaTopeRequest,
    CrearValidacionRequest,
    EvaluarTrayectoriaRequest,
    EvidenciaExperienciaAlternativaDTO,
    InhabilidadLegalInputDTO,
    ModalidadContratacion,
    OrigenFondos,
    RegimenContractual,
    RegistrarAsignacionProveedorRequest,
    ResolverRevisionHumanaRequest,
    VerificarLegalRequest,
)
from govtech_api.main import create_app
from tests.test_emergencia_procesos import FakeCromaGateway


def _contexto(
    *,
    emergencia_id: str = "EMG-2026-CHOCO",
    actor_id: str = "ACT-ALC-001",
    actor_tipo: ActorTipo = "PUBLICO",
    origen_fondos: OrigenFondos = "PUBLICO",
    proposito_gasto: str = "Suministro de agua potable y rehabilitación de acueducto",
    rubro_id: str = "RUB-AGUA",
    modalidad: ModalidadContratacion = "CONTRATACION_DIRECTA",
    regimen_declarado: RegimenContractual | None = "LEY_80_ESTATUTO_GENERAL",
    fundamento_regimen: str | None = "Ley 80 de 1993 Art. 42 - Urgencia Manifiesta",
) -> ContextoOperacionDTO:
    return ContextoOperacionDTO(
        emergencia_id=emergencia_id,
        actor_id=actor_id,
        actor_tipo=actor_tipo,
        origen_fondos=origen_fondos,
        proposito_gasto=proposito_gasto,
        rubro_id=rubro_id,
        modalidad=modalidad,
        regimen_declarado=regimen_declarado,
        fundamento_regimen=fundamento_regimen,
    )


def _rues_activa(
    *,
    nit: str = "900123456",
    last_renewed_year: int = 2026,
    registration_date: str = "2018-04-10",
) -> dict[str, object]:
    return {
        "found": True,
        "entity": {
            "nit": nit,
            "business_name": "CONSTRUCTORA DEL PACIFICO S.A.S.",
            "registration_status": "ACTIVA",
            "last_renewed_year": last_renewed_year,
            "registration_date": registration_date,
        },
    }


def _politica_req(
    *,
    version: str = "v1",
    vigente_desde: str = "2026-12-12",
    umbral_antiguedad_dias: int = 365,
    minimo_contratos_acreditados: int = 3,
    tope_inscripcion_tardia_cop: int = 80_000_000,
    tope_trayectoria_limitada_cop: int = 120_000_000,
    responsable: str = "Coordinador Emergencia",
    motivo: str = "Calibración inicial de topes individuales para la emergencia",
) -> CrearPoliticaTopeRequest:
    return CrearPoliticaTopeRequest(
        version=version,
        vigente_desde=vigente_desde,
        umbral_antiguedad_dias=umbral_antiguedad_dias,
        minimo_contratos_acreditados=minimo_contratos_acreditados,
        tope_inscripcion_tardia_cop=tope_inscripcion_tardia_cop,
        tope_trayectoria_limitada_cop=tope_trayectoria_limitada_cop,
        responsable=responsable,
        motivo=motivo,
    )


async def _crear_y_verificar_legal_limpia(
    client: httpx.AsyncClient,
    *,
    proveedor_id: str = "PROV-01",
    proveedor_documento: str = "NIT 900123456",
    emergencia_id: str = "EMG-2026-CHOCO",
    rubro_id: str = "RUB-AGUA",
    proposito_gasto: str = "Suministro de agua potable y rehabilitación de acueducto",
) -> str:
    res_init = await client.post(
        "/api/control-previo/validaciones",
        json=CrearValidacionRequest(
            proveedor_id=proveedor_id,
            proveedor_documento=proveedor_documento,
            contexto=_contexto(
                emergencia_id=emergencia_id,
                rubro_id=rubro_id,
                proposito_gasto=proposito_gasto,
            ),
        ).model_dump(),
    )
    assert res_init.status_code == 201
    validacion_id = res_init.json()["validacion_id"]

    res_legal = await client.post(
        f"/api/control-previo/validaciones/{validacion_id}/verificar-legal",
        json=VerificarLegalRequest(tiene_rup=False).model_dump(),
    )
    assert res_legal.status_code == 200
    assert res_legal.json()["verificacion_legal_limpia"] is True
    return validacion_id


@pytest.mark.asyncio
async def test_sin_politica_vigente_no_usa_umbrales_arbitrarios_y_bloquea() -> None:
    fake = FakeCromaGateway(
        rues_by_nit={"900123456": _rues_activa()},
        secop_profiles={"900123456": {"found": True, "as_contractor": {"contracts": 10}}},
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        validacion_id = await _crear_y_verificar_legal_limpia(client)

        res_eval = await client.post(
            f"/api/control-previo/validaciones/{validacion_id}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest().model_dump(),
        )
        assert res_eval.status_code == 200
        body = res_eval.json()

    assert body["estado_validacion"] == "PENDIENTE DE REVISIÓN HUMANA"
    assert body["bloquea_asignacion"] is True
    assert body["autoriza_operacion"] is False
    assert body["politica_version_aplicada"] is None
    assert body["tope_individual_cop"] is None
    assert any("política versionada vigente" in m for m in body["motivos_pendientes"])


@pytest.mark.asyncio
async def test_secop_vacio_con_evidencia_alternativa_verificada_valida_y_conserva_procedencia() -> None:
    fake = FakeCromaGateway(
        rues_by_nit={"900123456": _rues_activa()},
        secop_profiles={"900123456": {"found": False, "as_contractor": {"contracts": 0}}},
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        res_pol = await client.post(
            "/api/control-previo/politicas-tope",
            json=_politica_req(version="v1", minimo_contratos_acreditados=3).model_dump(),
        )
        assert res_pol.status_code == 201

        validacion_id = await _crear_y_verificar_legal_limpia(client)

        evidencias = [
            EvidenciaExperienciaAlternativaDTO(
                procedencia="CONTRATOS_SECTOR_PRIVADO",
                referencia="ACTA-LIQ-2024-01",
                contratos_acreditados=2,
                verificada=True,
            ),
            EvidenciaExperienciaAlternativaDTO(
                procedencia="CERTIFICACION_CAMARA_COMERCIO",
                referencia="CERT-EXP-2025-09",
                contratos_acreditados=1,
                verificada=True,
            ),
            EvidenciaExperienciaAlternativaDTO(
                procedencia="DECLARACION_SIN_SOPORTE",
                referencia="DECL-001",
                contratos_acreditados=5,
                verificada=False,
            ),
        ]
        res_eval = await client.post(
            f"/api/control-previo/validaciones/{validacion_id}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest(evidencia_alternativa=evidencias).model_dump(),
        )
        assert res_eval.status_code == 200
        body = res_eval.json()

    assert body["estado_validacion"] == "VALIDADO"
    assert body["bloquea_asignacion"] is False
    assert body["autoriza_operacion"] is False
    assert body["politica_version_aplicada"] == "v1"
    assert body["tope_individual_cop"] is None
    assert len(body["evidencia_experiencia_registrada"]) == 3
    procedencias = {ev["procedencia"] for ev in body["evidencia_experiencia_registrada"]}
    assert procedencias == {
        "CONTRATOS_SECTOR_PRIVADO",
        "CERTIFICACION_CAMARA_COMERCIO",
        "DECLARACION_SIN_SOPORTE",
    }


@pytest.mark.asyncio
async def test_secop_vacio_sin_trayectoria_suficiente_o_inscripcion_tardia_aplica_tope_reducido() -> None:
    fake = FakeCromaGateway(
        rues_by_nit={
            "900111222": _rues_activa(nit="900111222"),
            "900333444": _rues_activa(nit="900333444"),
        },
        secop_profiles={
            "900111222": {"found": False, "as_contractor": {"contracts": 0}},
            "900333444": {"found": True, "as_contractor": {"contracts": 5}},
        },
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        res_pol = await client.post(
            "/api/control-previo/politicas-tope",
            json=_politica_req(
                version="v1",
                minimo_contratos_acreditados=3,
                tope_inscripcion_tardia_cop=75_000_000,
                tope_trayectoria_limitada_cop=110_000_000,
            ).model_dump(),
        )
        assert res_pol.status_code == 201

        # Caso A: SECOP vacío + evidencia alternativa verificada insuficiente (solo 1 < 3; no verificada no suma)
        val_lim_id = await _crear_y_verificar_legal_limpia(
            client, proveedor_id="PROV-LIM", proveedor_documento="NIT 900111222"
        )
        res_lim = await client.post(
            f"/api/control-previo/validaciones/{val_lim_id}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest(
                evidencia_alternativa=[
                    EvidenciaExperienciaAlternativaDTO(
                        procedencia="CONTRATOS_SECTOR_PRIVADO",
                        referencia="ACTA-1",
                        contratos_acreditados=1,
                        verificada=True,
                    ),
                    EvidenciaExperienciaAlternativaDTO(
                        procedencia="SIN_VERIFICAR",
                        referencia="BORRADOR-2",
                        contratos_acreditados=4,
                        verificada=False,
                    ),
                ]
            ).model_dump(),
        )
        assert res_lim.status_code == 200
        body_lim = res_lim.json()
        assert body_lim["estado_validacion"] == "VALIDADO CON TOPE REDUCIDO"
        assert body_lim["bloquea_asignacion"] is False
        assert body_lim["autoriza_operacion"] is False
        assert body_lim["tope_individual_cop"] == 110_000_000
        assert body_lim["politica_version_aplicada"] == "v1"
        assert body_lim["margen_individual_disponible_cop"] == 110_000_000

        # Caso B: inscripción tardía -> tope de inscripción tardía
        val_tardia_id = await _crear_y_verificar_legal_limpia(
            client, proveedor_id="PROV-TAR", proveedor_documento="NIT 900333444"
        )
        res_tardia = await client.post(
            f"/api/control-previo/validaciones/{val_tardia_id}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest(inscripcion_tardia=True).model_dump(),
        )
        assert res_tardia.status_code == 200
        body_tardia = res_tardia.json()
        assert body_tardia["estado_validacion"] == "VALIDADO CON TOPE REDUCIDO"
        assert body_tardia["bloquea_asignacion"] is False
        assert body_tardia["tope_individual_cop"] == 75_000_000
        assert body_tardia["politica_version_aplicada"] == "v1"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("caso", "pep_payload", "sanctions_payload", "reg_date", "ciiu_inc", "conflicto", "texto_senal"),
    [
        (
            "pep_exposed_now",
            {
                "found": True,
                "exposed_now": True,
                "related_to_exposed_now": False,
                "raw_payload": {"cargo_secreto": "PEP_RAW_SECRET"},
                "related_parties": [{"nombre": "Tercero Oculto"}],
            },
            [],
            "2018-04-10",
            False,
            False,
            "Coincidencia PEP",
        ),
        (
            "pep_related_to_exposed_now",
            {
                "found": True,
                "exposed_now": False,
                "related_to_exposed_now": True,
                "family_members": [{"doc": "1010101010"}],
            },
            [],
            "2018-04-10",
            False,
            False,
            "Coincidencia PEP",
        ),
        (
            "sanciones_secop_sin_causal_legal",
            {"found": False, "exposed_now": False, "related_to_exposed_now": False},
            [{"sanction_id": "S-01", "secret_detail": "DETALLE_CRUDO_SANCION"}],
            "2018-04-10",
            False,
            False,
            "Sanciones registradas en SECOP",
        ),
        (
            "constitucion_reciente",
            {"found": False, "exposed_now": False, "related_to_exposed_now": False},
            [],
            "2026-10-01",
            False,
            False,
            "Constitución reciente",
        ),
        (
            "ciiu_incongruente",
            {"found": False, "exposed_now": False, "related_to_exposed_now": False},
            [],
            "2018-04-10",
            True,
            False,
            "CIIU",
        ),
        (
            "posible_conflicto_interes",
            {"found": False, "exposed_now": False, "related_to_exposed_now": False},
            [],
            "2018-04-10",
            False,
            True,
            "conflicto de interés",
        ),
    ],
)
async def test_senales_contextuales_nunca_rechazan_y_no_exponen_payloads_crudos(
    caso: str,
    pep_payload: dict[str, object],
    sanctions_payload: list[dict[str, object]],
    reg_date: str,
    ciiu_inc: bool,
    conflicto: bool,
    texto_senal: str,
) -> None:
    nit = "900555666"
    fake = FakeCromaGateway(
        rues_by_nit={nit: _rues_activa(nit=nit, registration_date=reg_date)},
        secop_profiles={nit: {"found": True, "as_contractor": {"contracts": 5}}},
        secop_sanctions={nit: sanctions_payload},
        pep_by_doc={nit: pep_payload},
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        await client.post(
            "/api/control-previo/politicas-tope",
            json=_politica_req(version="v1", umbral_antiguedad_dias=365).model_dump(),
        )
        val_id = await _crear_y_verificar_legal_limpia(
            client, proveedor_id=f"PROV-{caso}", proveedor_documento=f"NIT {nit}"
        )

        res_eval = await client.post(
            f"/api/control-previo/validaciones/{val_id}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest(
                ciiu_incongruente=ciiu_inc,
                posible_conflicto_interes=conflicto,
            ).model_dump(),
        )
        assert res_eval.status_code == 200
        body = res_eval.json()

    assert body["estado_validacion"] == "PENDIENTE DE REVISIÓN HUMANA"
    assert body["bloquea_asignacion"] is True
    assert body["autoriza_operacion"] is False
    assert len(body["senales_riesgo_pendientes"]) >= 1
    assert any(texto_senal in s for s in body["senales_riesgo_pendientes"])

    serialized = json.dumps(body, ensure_ascii=False)
    for forbidden in ("PEP_RAW_SECRET", "Tercero Oculto", "family_members", "1010101010", "DETALLE_CRUDO_SANCION"):
        assert forbidden not in serialized


@pytest.mark.asyncio
async def test_resolucion_humana_motivada_y_guardas_legales() -> None:
    nit_pendiente_legal = "900777888"
    nit_senal_contextual = "900888999"
    fake = FakeCromaGateway(
        rues_by_nit={
            nit_pendiente_legal: {"found": False, "entity": None},
            nit_senal_contextual: _rues_activa(nit=nit_senal_contextual, registration_date="2026-10-01"),
        },
        secop_profiles={
            nit_senal_contextual: {"found": True, "as_contractor": {"contracts": 4}},
        },
        pep_by_doc={
            nit_senal_contextual: {"found": True, "exposed_now": True, "related_to_exposed_now": False},
        },
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        await client.post(
            "/api/control-previo/politicas-tope",
            json=_politica_req(version="v1", tope_trayectoria_limitada_cop=90_000_000).model_dump(),
        )

        # 1) Caso con falla/no-match RUES (verificacion_legal_limpia=False, sin bloqueo duro):
        # el Coordinador puede resolverlo manualmente con evidencia oficial (evidencia_ref).
        res_init_1 = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-NO-RUES",
                proveedor_documento=f"NIT {nit_pendiente_legal}",
                contexto=_contexto(),
            ).model_dump(),
        )
        val_1_id = res_init_1.json()["validacion_id"]
        res_verif_1 = await client.post(
            f"/api/control-previo/validaciones/{val_1_id}/verificar-legal",
            json=VerificarLegalRequest(tiene_rup=False).model_dump(),
        )
        assert res_verif_1.json()["verificacion_legal_limpia"] is False
        assert res_verif_1.json()["bloqueo_duro_legal"] is False

        # Guarda: no puede emitir RECHAZADO sin confirmar_inhabilidad_o_falsedad=True (422)
        res_err_rechazo = await client.post(
            f"/api/control-previo/validaciones/{val_1_id}/resolver-revision-humana",
            json=ResolverRevisionHumanaRequest(
                responsable="Coordinador Legal",
                decision="RECHAZADO",
                motivo="Intento de rechazo sin confirmación",
                evidencia_ref="ACTA-ERR-02",
                confirmar_inhabilidad_o_falsedad=False,
            ).model_dump(),
        )
        assert res_err_rechazo.status_code == 422

        # Puede resolver manualmente con evidencia_ref oficial cuando no hay bloqueo_duro_legal
        res_manual_ok = await client.post(
            f"/api/control-previo/validaciones/{val_1_id}/resolver-revision-humana",
            json=ResolverRevisionHumanaRequest(
                responsable="Coordinador Legal",
                decision="VALIDADO CON TOPE REDUCIDO",
                motivo="Certificado RUES verificado manualmente en cámara de comercio",
                evidencia_ref="CERT-CAMARA-2026-01",
                criterio_tope_reducido="TRAYECTORIA_LIMITADA",
            ).model_dump(),
        )
        assert res_manual_ok.status_code == 200
        assert res_manual_ok.json()["estado_validacion"] == "VALIDADO CON TOPE REDUCIDO"
        assert res_manual_ok.json()["politica_version_aplicada"] == "v1"

        # Guarda: con bloqueo_duro_legal=True nunca puede emitir VALIDADO ni VALIDADO CON TOPE REDUCIDO (422)
        res_init_bloqueo = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-BLOQUEO",
                proveedor_documento=f"NIT {nit_pendiente_legal}",
                contexto=_contexto(),
            ).model_dump(),
        )
        val_bloqueo_id = res_init_bloqueo.json()["validacion_id"]
        res_verif_bloqueo = await client.post(
            f"/api/control-previo/validaciones/{val_bloqueo_id}/verificar-legal",
            json=VerificarLegalRequest(
                tiene_rup=False,
                falsedad_documental_confirmada=True,
                evidencia_falsedad_ref="ACTA-FALSEDAD-01",
            ).model_dump(),
        )
        assert res_verif_bloqueo.json()["bloqueo_duro_legal"] is True

        for decision, criterio in [("VALIDADO", None), ("VALIDADO CON TOPE REDUCIDO", "TRAYECTORIA_LIMITADA")]:
            res_err = await client.post(
                f"/api/control-previo/validaciones/{val_bloqueo_id}/resolver-revision-humana",
                json=ResolverRevisionHumanaRequest(
                    responsable="Coordinador Legal",
                    decision=decision,
                    motivo="Intento de habilitar con bloqueo duro legal",
                    evidencia_ref="ACTA-ERR-01",
                    criterio_tope_reducido=criterio,
                ).model_dump(),
            )
            assert res_err.status_code == 422

        # 2) Caso con verificación legal limpia pero señal contextual (PEP + constitución reciente)
        val_2_id = await _crear_y_verificar_legal_limpia(
            client, proveedor_id="PROV-SENAL", proveedor_documento=f"NIT {nit_senal_contextual}"
        )
        res_eval_2 = await client.post(
            f"/api/control-previo/validaciones/{val_2_id}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest().model_dump(),
        )
        assert res_eval_2.json()["estado_validacion"] == "PENDIENTE DE REVISIÓN HUMANA"

        # Resolución humana motivada hacia VALIDADO CON TOPE REDUCIDO
        res_ok_tope = await client.post(
            f"/api/control-previo/validaciones/{val_2_id}/resolver-revision-humana",
            json=ResolverRevisionHumanaRequest(
                responsable="María Coordinadora",
                decision="VALIDADO CON TOPE REDUCIDO",
                motivo="PEP sin conflicto directo en el municipio y empresa reciente verificada",
                evidencia_ref="ACTA-COMITE-2026-12",
                fecha="2026-12-12",
                criterio_tope_reducido="TRAYECTORIA_LIMITADA",
            ).model_dump(),
        )
        assert res_ok_tope.status_code == 200
        body_ok = res_ok_tope.json()
        assert body_ok["estado_validacion"] == "VALIDADO CON TOPE REDUCIDO"
        assert body_ok["bloquea_asignacion"] is False
        assert body_ok["autoriza_operacion"] is False
        assert body_ok["tope_individual_cop"] == 90_000_000
        assert body_ok["senales_riesgo_pendientes"] == []
        assert len(body_ok["historial_resoluciones"]) == 1
        reg = body_ok["historial_resoluciones"][0]
        assert reg["responsable"] == "María Coordinadora"
        assert reg["motivo"] == "PEP sin conflicto directo en el municipio y empresa reciente verificada"
        assert reg["evidencia_ref"] == "ACTA-COMITE-2026-12"
        assert reg["fecha"] == "2026-12-12"
        assert reg["nuevo_estado"] == "VALIDADO CON TOPE REDUCIDO"

        # También permite resolver motivadamente hacia VALIDADO
        res_ok_val = await client.post(
            f"/api/control-previo/validaciones/{val_2_id}/resolver-revision-humana",
            json=ResolverRevisionHumanaRequest(
                responsable="María Coordinadora",
                decision="VALIDADO",
                motivo="Se acreditó experiencia adicional posterior",
                evidencia_ref="ACTA-COMITE-2026-13",
                fecha="2026-12-12",
            ).model_dump(),
        )
        assert res_ok_val.status_code == 200
        assert res_ok_val.json()["estado_validacion"] == "VALIDADO"
        assert res_ok_val.json()["tope_individual_cop"] is None
        assert len(res_ok_val.json()["historial_resoluciones"]) == 2

        res_bitacora = await client.get("/api/control-previo/bitacora")
        assert res_bitacora.status_code == 200
        eventos = [e for e in res_bitacora.json() if e["validacion_id"] == val_2_id]
        tipos = [e["tipo_evento"] for e in eventos]
        assert tipos.count("RESOLUCION_HUMANA_VALIDACION") == 2


@pytest.mark.asyncio
async def test_tope_individual_acumulado_en_emergencia_y_alcance_por_gasto() -> None:
    nit = "900222333"
    fake = FakeCromaGateway(
        rues_by_nit={nit: _rues_activa(nit=nit)},
        secop_profiles={nit: {"found": False, "as_contractor": {"contracts": 0}}},
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        await client.post(
            "/api/control-previo/politicas-tope",
            json=_politica_req(version="v1", tope_trayectoria_limitada_cop=100_000_000).model_dump(),
        )

        val_gasto_1 = await _crear_y_verificar_legal_limpia(
            client,
            proveedor_id="PROV-ACUM",
            proveedor_documento=f"NIT {nit}",
            emergencia_id="EMG-2026-CHOCO",
            rubro_id="RUB-AGUA",
            proposito_gasto="Suministro de tanques",
        )
        res_eval_1 = await client.post(
            f"/api/control-previo/validaciones/{val_gasto_1}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest().model_dump(),
        )
        assert res_eval_1.json()["tope_individual_cop"] == 100_000_000
        assert res_eval_1.json()["margen_individual_disponible_cop"] == 100_000_000

        # Primera asignación acumulada: 40M -> margen 60M
        res_asig_1 = await client.post(
            "/api/control-previo/asignaciones-acumuladas",
            json=RegistrarAsignacionProveedorRequest(
                emergencia_id="EMG-2026-CHOCO",
                proveedor_documento=f"NIT {nit}",
                monto_cop=40_000_000,
            ).model_dump(),
        )
        assert res_asig_1.status_code == 201
        assert res_asig_1.json()["acumulado_proveedor_emergencia_cop"] == 40_000_000

        res_get_1 = await client.get(f"/api/control-previo/validaciones/{val_gasto_1}")
        assert res_get_1.json()["acumulado_proveedor_emergencia_cop"] == 40_000_000
        assert res_get_1.json()["margen_individual_disponible_cop"] == 60_000_000
        assert res_get_1.json()["autoriza_operacion"] is False

        # Asignación en OTRA emergencia no altera EMG-2026-CHOCO
        await client.post(
            "/api/control-previo/asignaciones-acumuladas",
            json=RegistrarAsignacionProveedorRequest(
                emergencia_id="EMG-2026-OTRA",
                proveedor_documento=f"NIT {nit}",
                monto_cop=50_000_000,
            ).model_dump(),
        )
        res_get_still = await client.get(f"/api/control-previo/validaciones/{val_gasto_1}")
        assert res_get_still.json()["acumulado_proveedor_emergencia_cop"] == 40_000_000
        assert res_get_still.json()["margen_individual_disponible_cop"] == 60_000_000

        # Segunda asignación en EMG-2026-CHOCO por 75M -> acumulado 115M -> margen clamped a 0
        res_asig_2 = await client.post(
            "/api/control-previo/asignaciones-acumuladas",
            json=RegistrarAsignacionProveedorRequest(
                emergencia_id="EMG-2026-CHOCO",
                proveedor_documento=nit,
                monto_cop=75_000_000,
            ).model_dump(),
        )
        assert res_asig_2.status_code == 201
        assert res_asig_2.json()["acumulado_proveedor_emergencia_cop"] == 115_000_000

        # Segunda validación del mismo proveedor para otro gasto en la misma emergencia
        val_gasto_2 = await _crear_y_verificar_legal_limpia(
            client,
            proveedor_id="PROV-ACUM",
            proveedor_documento=f"NIT {nit}",
            emergencia_id="EMG-2026-CHOCO",
            rubro_id="RUB-ALOJAMIENTO",
            proposito_gasto="Alquiler de carpas",
        )
        res_eval_2 = await client.post(
            f"/api/control-previo/validaciones/{val_gasto_2}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest().model_dump(),
        )
        body_2 = res_eval_2.json()
        assert body_2["contexto"]["rubro_id"] == "RUB-ALOJAMIENTO"
        assert body_2["acumulado_proveedor_emergencia_cop"] == 115_000_000
        assert body_2["margen_individual_disponible_cop"] == 0
        assert body_2["autoriza_operacion"] is False


@pytest.mark.asyncio
async def test_versionamiento_prospectivo_de_politica_no_reescribe_decisiones_pasadas() -> None:
    nit_1 = "900444555"
    nit_2 = "900666777"
    fake = FakeCromaGateway(
        rues_by_nit={
            nit_1: _rues_activa(nit=nit_1),
            nit_2: _rues_activa(nit=nit_2),
        },
        secop_profiles={
            nit_1: {"found": False, "as_contractor": {"contracts": 0}},
            nit_2: {"found": False, "as_contractor": {"contracts": 0}},
        },
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        # 1) Registrar política v1 y evaluar proveedor 1 bajo v1
        res_v1 = await client.post(
            "/api/control-previo/politicas-tope",
            json=_politica_req(
                version="v1",
                vigente_desde="2026-12-12",
                tope_trayectoria_limitada_cop=100_000_000,
            ).model_dump(),
        )
        assert res_v1.status_code == 201

        val_1_id = await _crear_y_verificar_legal_limpia(
            client, proveedor_id="PROV-V1", proveedor_documento=f"NIT {nit_1}"
        )
        res_eval_1 = await client.post(
            f"/api/control-previo/validaciones/{val_1_id}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest().model_dump(),
        )
        assert res_eval_1.status_code == 200
        assert res_eval_1.json()["politica_version_aplicada"] == "v1"
        assert res_eval_1.json()["tope_individual_cop"] == 100_000_000

        # 2) Registrar política v2 con parámetros distintos
        res_v2 = await client.post(
            "/api/control-previo/politicas-tope",
            json=_politica_req(
                version="v2",
                vigente_desde="2026-12-12",
                tope_trayectoria_limitada_cop=250_000_000,
                motivo="Ajuste prospectivo de tope por actualización de costos",
            ).model_dump(),
        )
        assert res_v2.status_code == 201

        res_list = await client.get("/api/control-previo/politicas-tope")
        assert [p["version"] for p in res_list.json()] == ["v1", "v2"]

        # 3) Nueva evaluación usa v2
        val_2_id = await _crear_y_verificar_legal_limpia(
            client, proveedor_id="PROV-V2", proveedor_documento=f"NIT {nit_2}"
        )
        res_eval_2 = await client.post(
            f"/api/control-previo/validaciones/{val_2_id}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest().model_dump(),
        )
        assert res_eval_2.status_code == 200
        assert res_eval_2.json()["politica_version_aplicada"] == "v2"
        assert res_eval_2.json()["tope_individual_cop"] == 250_000_000

        # 4) Decisión pasada bajo v1 NO fue reescrita
        res_get_1 = await client.get(f"/api/control-previo/validaciones/{val_1_id}")
        assert res_get_1.status_code == 200
        assert res_get_1.json()["politica_version_aplicada"] == "v1"
        assert res_get_1.json()["tope_individual_cop"] == 100_000_000

        # 5) Ambas políticas están en BitacoraAuditable con secuencia y cadena hash intacta
        res_bitacora = await client.get("/api/control-previo/bitacora")
        entradas = res_bitacora.json()
        eventos_pol = [
            e for e in entradas if e["tipo_evento"] == "REGISTRO_POLITICA_TOPE_INDIVIDUAL"
        ]
        assert [e["evidencia_ref"] for e in eventos_pol] == ["v1", "v2"]
        for prev, curr in zip(entradas, entradas[1:]):
            assert curr["prev_hash"] == prev["hash"]


@pytest.mark.asyncio
async def test_service_seam_directo_y_error_404_en_rutas() -> None:
    fake = FakeCromaGateway(
        rues_by_nit={"900999000": _rues_activa(nit="900999000")},
        secop_profiles={"900999000": {"found": True, "as_contractor": {"contracts": 4}}},
    )
    service = ControlPrevioService(croma_gateway=fake, today=lambda: date(2026, 12, 12))
    service.registrar_politica_tope(_politica_req(version="v1"))

    val = service.iniciar_validacion(
        CrearValidacionRequest(
            proveedor_id="PROV-SVC",
            proveedor_documento="NIT 900999000",
            contexto=_contexto(),
        )
    )
    val = await service.verificar_identidad_y_requisitos_legales(
        val.validacion_id, VerificarLegalRequest(tiene_rup=False)
    )
    val = await service.evaluar_trayectoria_y_senales(
        val.validacion_id, EvaluarTrayectoriaRequest()
    )
    assert val.estado_validacion == "VALIDADO"
    assert val.bloquea_asignacion is False
    assert val.autoriza_operacion is False

    # Bloqueo duro legal impide resolver hacia VALIDADO incluso si se llama el seam directamente
    val_bloqueado = service.iniciar_validacion(
        CrearValidacionRequest(
            proveedor_id="PROV-INH",
            proveedor_documento="NIT 900999000",
            contexto=_contexto(),
        )
    )
    await service.verificar_identidad_y_requisitos_legales(
        val_bloqueado.validacion_id,
        VerificarLegalRequest(
            tiene_rup=False,
            hallazgos_legales=[
                InhabilidadLegalInputDTO(
                    fuente_oficial_vigente=True,
                    identidad_inequivoca=True,
                    aplicable_al_regimen=True,
                    en_firme=True,
                    requiere_firmeza=True,
                    tipo_hallazgo="INHABILIDAD_LEGAL",
                    referencia_evidencia="SANCION-FIRME-99",
                )
            ],
        ),
    )
    with pytest.raises(ValueError, match="Bloqueo Duro"):
        service.resolver_revision_humana(
            val_bloqueado.validacion_id,
            ResolverRevisionHumanaRequest(
                responsable="Coordinador",
                decision="VALIDADO",
                motivo="Intento inválido",
                evidencia_ref="REF-1",
            ),
        )

    assert service.verificar_integridad_bitacora() is True
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        res_404_eval = await client.post(
            "/api/control-previo/validaciones/VAL-INEXISTENTE/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest().model_dump(),
        )
        assert res_404_eval.status_code == 404

        res_404_res = await client.post(
            "/api/control-previo/validaciones/VAL-INEXISTENTE/resolver-revision-humana",
            json=ResolverRevisionHumanaRequest(
                responsable="Coordinador",
                decision="VALIDADO",
                motivo="No existe",
                evidencia_ref="REF-404",
            ).model_dump(),
        )
        assert res_404_res.status_code == 404


@pytest.mark.asyncio
async def test_hallazgos_code_review_pii_politica_prospectiva_regimen_y_rol_coordinador() -> None:
    fake = FakeCromaGateway(
        rues_by_nit={"1098765432": _rues_activa(nit="1098765432")},
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        # 1) Minimización de PII desde iniciar_validacion (DTO y bitácora)
        res_pn = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-PN-PII",
                proveedor_documento="CC 1098765432",
                contexto=_contexto(regimen_declarado="SIN_DETERMINAR", fundamento_regimen=None),
            ).model_dump(),
        )
        assert res_pn.status_code == 201
        body_pn = res_pn.json()
        val_pn_id = body_pn["validacion_id"]
        assert body_pn["proveedor_documento"] == "***5432"
        assert "1098765432" not in str(body_pn)

        res_bitacora = await client.get("/api/control-previo/bitacora")
        assert res_bitacora.status_code == 200
        assert "1098765432" not in str(res_bitacora.json())

        # 2) Política retrospectiva rechazada (422)
        res_retro = await client.post(
            "/api/control-previo/politicas-tope",
            json=_politica_req(version="v-retro", vigente_desde="2026-12-11").model_dump(),
        )
        assert res_retro.status_code == 422

        # 3) Protección de rol COORDINADOR en endpoints exclusivos (403 para ACTOR/AUDITOR)
        for rol in ("ACTOR", "AUDITOR"):
            r1 = await client.post(
                f"/api/control-previo/validaciones/{val_pn_id}/resolver-regimen",
                headers={"X-Usuario-Rol": rol},
                json={
                    "responsable": "Alguien",
                    "regimen_aplicable": "LEY_1523_DERECHO_PRIVADO",
                    "fundamento": "Art. 66",
                    "motivo": "Intento sin rol",
                    "evidencia_ref": "ACTA-1",
                },
            )
            assert r1.status_code == 403

            r2 = await client.post(
                "/api/control-previo/politicas-tope",
                headers={"X-Usuario-Rol": rol},
                json=_politica_req(version="v-unauth").model_dump(),
            )
            assert r2.status_code == 403

            r3 = await client.post(
                f"/api/control-previo/validaciones/{val_pn_id}/resolver-revision-humana",
                headers={"X-Usuario-Rol": rol},
                json=ResolverRevisionHumanaRequest(
                    responsable="Alguien",
                    decision="RECHAZADO",
                    motivo="Intento sin rol",
                    evidencia_ref="ACTA-2",
                    confirmar_inhabilidad_o_falsedad=True,
                ).model_dump(),
            )
            assert r3.status_code == 403

        # 4) resolver_revision_humana exige estado_regimen == DEFINIDO incluso para RECHAZADO
        res_sin_reg = await client.post(
            f"/api/control-previo/validaciones/{val_pn_id}/resolver-revision-humana",
            json=ResolverRevisionHumanaRequest(
                responsable="Coordinador",
                decision="RECHAZADO",
                motivo="Intento sin régimen definido",
                evidencia_ref="ACTA-3",
                confirmar_inhabilidad_o_falsedad=True,
            ).model_dump(),
        )
        assert res_sin_reg.status_code == 422

        # 5) Resolver régimen y probar que VALIDADO exige política vigente y registra su versión
        res_reg_ok = await client.post(
            f"/api/control-previo/validaciones/{val_pn_id}/resolver-regimen",
            json={
                "responsable": "Coordinador",
                "regimen_aplicable": "LEY_1523_DERECHO_PRIVADO",
                "fundamento": "Art. 66 Ley 1523 de 2012",
                "motivo": "Régimen definido",
                "evidencia_ref": "ACTA-REG-01",
            },
        )
        assert res_reg_ok.status_code == 200

        res_sin_pol = await client.post(
            f"/api/control-previo/validaciones/{val_pn_id}/resolver-revision-humana",
            json=ResolverRevisionHumanaRequest(
                responsable="Coordinador",
                decision="VALIDADO",
                motivo="Sin política vigente",
                evidencia_ref="ACTA-4",
            ).model_dump(),
        )
        assert res_sin_pol.status_code == 422

        res_pol_ok = await client.post(
            "/api/control-previo/politicas-tope",
            json=_politica_req(version="v-prospectiva", vigente_desde="2026-12-12").model_dump(),
        )
        assert res_pol_ok.status_code == 201

        res_val_ok = await client.post(
            f"/api/control-previo/validaciones/{val_pn_id}/resolver-revision-humana",
            json=ResolverRevisionHumanaRequest(
                responsable="Coordinador",
                decision="VALIDADO",
                motivo="Habilitado con política vigente",
                evidencia_ref="ACTA-5",
            ).model_dump(),
        )
        assert res_val_ok.status_code == 200
        assert res_val_ok.json()["politica_version_aplicada"] == "v-prospectiva"
