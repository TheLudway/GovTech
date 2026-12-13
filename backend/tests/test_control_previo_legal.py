from __future__ import annotations

import json
from datetime import date

import httpx
import pytest

from govtech_api.control_previo import ControlPrevioService
from govtech_api.control_previo_schemas import (
    ActorTipo,
    ContextoOperacionDTO,
    CrearValidacionRequest,
    InhabilidadLegalInputDTO,
    ModalidadContratacion,
    OrigenFondos,
    RegimenContractual,
    ResolverRegimenRequest,
    TipoHallazgoLegal,
    VerificarLegalRequest,
)
from govtech_api.croma_gateway import CromaUpstreamError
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
    registration_status: str = "ACTIVA",
    registration_date: str = "2018-04-10",
) -> dict[str, object]:
    return {
        "found": True,
        "entity": {
            "nit": nit,
            "business_name": "CONSTRUCTORA DEL PACIFICO S.A.S.",
            "registration_status": registration_status,
            "last_renewed_year": last_renewed_year,
            "registration_date": registration_date,
            "related_parties": [
                {"name": "Persona Relacionada Secreta", "document": "1098765432", "role": "REP_LEGAL"}
            ],
            "raw_payload": {"internal_token": "DO_NOT_LEAK", "address": "Calle 10 # 20-30"},
        },
    }


@pytest.mark.asyncio
async def test_consulta_traceability_and_pii_minimization() -> None:
    fake = FakeCromaGateway(
        rues_by_nit={
            "1098765432": _rues_activa(nit="1098765432", last_renewed_year=2026),
            "900123456": _rues_activa(nit="900123456", last_renewed_year=2026),
        }
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        # 1) Persona natural (cédula) -> identificador_consultado debe quedar enmascarado
        res_pn = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-PN-01",
                proveedor_documento="CC 1098765432",
                contexto=_contexto(modalidad="CONTRATACION_DIRECTA"),
            ).model_dump(),
        )
        assert res_pn.status_code == 201
        val_pn_id = res_pn.json()["validacion_id"]

        res_verif_pn = await client.post(
            f"/api/control-previo/validaciones/{val_pn_id}/verificar-legal",
            json=VerificarLegalRequest(tiene_rup=False).model_dump(),
        )
        assert res_verif_pn.status_code == 200
        body_pn = res_verif_pn.json()

        assert len(body_pn["consultas_legales"]) == 1
        consulta_pn = body_pn["consultas_legales"][0]
        assert consulta_pn["fuente"] == "RUES"
        assert consulta_pn["identificador_consultado"] == "***5432"
        assert consulta_pn["metodo"] == "CROMA_API"
        assert consulta_pn["fecha_consulta"] == "2026-12-12"
        assert consulta_pn["vigencia_estado"] == "VIGENTE"
        assert consulta_pn["resultado"] == "CONFIRMADO"
        assert consulta_pn["referencia_evidencia"] == "RUES_ACTIVA_RENOV_2026"

        # No se conservan related_parties ni payloads crudos de terceros en la respuesta
        serialized_pn = json.dumps(body_pn)
        assert "related_parties" not in serialized_pn
        assert "Persona Relacionada Secreta" not in serialized_pn
        assert "DO_NOT_LEAK" not in serialized_pn
        assert "raw_payload" not in serialized_pn

        # 2) Persona jurídica (NIT de 9 dígitos que inicia en 9) -> conserva NIT
        res_pj = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-PJ-01",
                proveedor_documento="900123456",
                contexto=_contexto(modalidad="LICITACION_PUBLICA"),
            ).model_dump(),
        )
        assert res_pj.status_code == 201
        val_pj_id = res_pj.json()["validacion_id"]

        res_verif_pj = await client.post(
            f"/api/control-previo/validaciones/{val_pj_id}/verificar-legal",
            json=VerificarLegalRequest(tiene_rup=True).model_dump(),
        )
        assert res_verif_pj.status_code == 200
        consulta_pj = res_verif_pj.json()["consultas_legales"][0]
        assert consulta_pj["identificador_consultado"] == "900123456"
        assert consulta_pj["resultado"] == "CONFIRMADO"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("caso", "rues_entry", "req_kwargs", "expected_resultado", "expected_vigencia"),
    [
        (
            "falla_fuente",
            CromaUpstreamError("/api/rues/entity", "Timeout RUES", status_code=504),
            {"tiene_rup": True},
            "FALLA_FUENTE",
            "DESCONOCIDA",
        ),
        (
            "respuesta_vencida",
            _rues_activa(nit="900111222", last_renewed_year=2026),
            {"tiene_rup": True, "respuesta_rues_vencida": True},
            "CONFIRMADO",
            "VENCIDA",
        ),
        (
            "identidad_ambigua",
            _rues_activa(nit="900111222", last_renewed_year=2026),
            {"tiene_rup": True, "identidad_ambigua": True},
            "IDENTIDAD_AMBIGUA",
            "DESCONOCIDA",
        ),
        (
            "rues_not_found",
            {"found": False, "entity": None},
            {"tiene_rup": True},
            "NO_ENCONTRADO",
            "DESCONOCIDA",
        ),
        (
            "matricula_cancelada",
            _rues_activa(nit="900111222", last_renewed_year=2026, registration_status="CANCELADA"),
            {"tiene_rup": True},
            "CONFIRMADO",
            "VENCIDA",
        ),
    ],
)
async def test_source_failure_expired_ambiguous_or_not_found_never_validates_nor_rejects(
    caso: str,
    rues_entry: dict[str, object] | Exception,
    req_kwargs: dict[str, object],
    expected_resultado: str,
    expected_vigencia: str,
) -> None:
    fake = FakeCromaGateway(rues_by_nit={"900111222": rues_entry})
    service = ControlPrevioService(croma_gateway=fake, today=lambda: date(2026, 12, 12))

    validacion = service.iniciar_validacion(
        CrearValidacionRequest(
            proveedor_id=f"PROV-{caso}",
            proveedor_documento="900111222",
            contexto=_contexto(modalidad="LICITACION_PUBLICA"),
        )
    )
    resultado = await service.verificar_identidad_y_requisitos_legales(
        validacion.validacion_id,
        VerificarLegalRequest(**req_kwargs),  # type: ignore[arg-type]
    )

    assert resultado.estado_validacion == "PENDIENTE DE REVISIÓN HUMANA"
    assert resultado.bloquea_asignacion is True
    assert resultado.verificacion_legal_limpia is False
    assert resultado.verificacion_legal_completada is False
    assert resultado.bloqueo_duro_legal is False
    assert resultado.autoriza_operacion is False
    assert resultado.consultas_legales[-1].resultado == expected_resultado
    assert resultado.consultas_legales[-1].vigencia_estado == expected_vigencia


@pytest.mark.asyncio
async def test_rues_activa_with_expired_renewal_depends_on_regime_and_modality() -> None:
    fake = FakeCromaGateway(
        rues_by_nit={
            "900222333": _rues_activa(nit="900222333", last_renewed_year=2024),
        }
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        # A) LICITACION_PUBLICA (requiere_renovacion_rues_vigente=True) -> queda pendiente
        res_lic = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-LIC",
                proveedor_documento="900222333",
                contexto=_contexto(modalidad="LICITACION_PUBLICA"),
            ).model_dump(),
        )
        assert res_lic.status_code == 201
        val_lic = res_lic.json()
        assert val_lic["requiere_renovacion_rues_vigente"] is True

        verif_lic = await client.post(
            f"/api/control-previo/validaciones/{val_lic['validacion_id']}/verificar-legal",
            json=VerificarLegalRequest(tiene_rup=True).model_dump(),
        )
        assert verif_lic.status_code == 200
        body_lic = verif_lic.json()
        assert body_lic["estado_validacion"] == "PENDIENTE DE REVISIÓN HUMANA"
        assert body_lic["verificacion_legal_limpia"] is False
        assert body_lic["verificacion_legal_completada"] is False
        assert body_lic["consultas_legales"][0]["vigencia_estado"] == "VENCIDA"
        assert body_lic["consultas_legales"][0]["resultado"] == "CONFIRMADO"

        # B) CONTRATACION_DIRECTA (requiere_renovacion_rues_vigente=False) -> no bloquea y alerta
        res_dir = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-DIR",
                proveedor_documento="900222333",
                contexto=_contexto(modalidad="CONTRATACION_DIRECTA"),
            ).model_dump(),
        )
        assert res_dir.status_code == 201
        val_dir = res_dir.json()
        assert val_dir["requiere_renovacion_rues_vigente"] is False

        verif_dir = await client.post(
            f"/api/control-previo/validaciones/{val_dir['validacion_id']}/verificar-legal",
            json=VerificarLegalRequest(tiene_rup=False).model_dump(),
        )
        assert verif_dir.status_code == 200
        body_dir = verif_dir.json()
        assert body_dir["verificacion_legal_limpia"] is True
        assert body_dir["verificacion_legal_completada"] is True
        assert body_dir["autoriza_operacion"] is False
        assert any("renovación vigente" in a for a in body_dir["alertas_no_bloqueantes"])


@pytest.mark.asyncio
async def test_rup_exemption_and_rues_execution() -> None:
    fake = FakeCromaGateway(
        rues_by_nit={
            "900333444": _rues_activa(nit="900333444", last_renewed_year=2026),
        }
    )
    service = ControlPrevioService(croma_gateway=fake, today=lambda: date(2026, 12, 12))

    # 1) Contratación directa (exento_rup=True), tiene_rup=False -> limpio y ejecuta RUES
    val_directa = service.iniciar_validacion(
        CrearValidacionRequest(
            proveedor_id="PROV-DIRECTA",
            proveedor_documento="900333444",
            contexto=_contexto(modalidad="CONTRATACION_DIRECTA"),
        )
    )
    assert val_directa.exento_rup is True

    res_directa = await service.verificar_identidad_y_requisitos_legales(
        val_directa.validacion_id,
        VerificarLegalRequest(tiene_rup=False),
    )
    assert res_directa.verificacion_legal_limpia is True
    assert res_directa.verificacion_legal_completada is True
    assert len(res_directa.consultas_legales) == 1
    assert res_directa.consultas_legales[0].fuente == "RUES"
    assert res_directa.consultas_legales[0].resultado == "CONFIRMADO"
    assert any("exento" in a.lower() for a in res_directa.alertas_no_bloqueantes)

    # 2) Licitación pública (exento_rup=False), tiene_rup=False -> PENDIENTE DE REVISIÓN HUMANA
    val_lic = service.iniciar_validacion(
        CrearValidacionRequest(
            proveedor_id="PROV-LIC-SIN-RUP",
            proveedor_documento="900333444",
            contexto=_contexto(modalidad="LICITACION_PUBLICA"),
        )
    )
    assert val_lic.exento_rup is False

    res_lic = await service.verificar_identidad_y_requisitos_legales(
        val_lic.validacion_id,
        VerificarLegalRequest(tiene_rup=False),
    )
    assert res_lic.estado_validacion == "PENDIENTE DE REVISIÓN HUMANA"
    assert res_lic.verificacion_legal_limpia is False
    assert res_lic.verificacion_legal_completada is False
    assert res_lic.bloquea_asignacion is True
    assert any("RUP" in m for m in res_lic.motivos_pendientes)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("tipo_hallazgo", "requiere_firmeza", "en_firme"),
    [
        ("INVESTIGACION_PRELIMINAR", False, False),
        ("HALLAZGO_AUDITORIA", False, False),
        ("IMPUTACION_FISCAL", False, False),
        ("ACUSACION_PENAL", False, False),
        ("NOTICIA_ADVERSA", False, False),
        ("INHABILIDAD_LEGAL", True, False),
    ],
)
async def test_non_firm_signals_and_investigations_never_reject(
    tipo_hallazgo: TipoHallazgoLegal,
    requiere_firmeza: bool,
    en_firme: bool,
) -> None:
    fake = FakeCromaGateway(
        rues_by_nit={"900444555": _rues_activa(nit="900444555", last_renewed_year=2026)}
    )
    service = ControlPrevioService(croma_gateway=fake, today=lambda: date(2026, 12, 12))

    val = service.iniciar_validacion(
        CrearValidacionRequest(
            proveedor_id="PROV-SENAL",
            proveedor_documento="900444555",
            contexto=_contexto(modalidad="CONTRATACION_DIRECTA"),
        )
    )
    res = await service.verificar_identidad_y_requisitos_legales(
        val.validacion_id,
        VerificarLegalRequest(
            tiene_rup=False,
            hallazgos_legales=[
                InhabilidadLegalInputDTO(
                    fuente_oficial_vigente=True,
                    identidad_inequivoca=True,
                    aplicable_al_regimen=True,
                    en_firme=en_firme,
                    requiere_firmeza=requiere_firmeza,
                    tipo_hallazgo=tipo_hallazgo,
                    referencia_evidencia=f"REF-{tipo_hallazgo}",
                )
            ],
        ),
    )

    assert res.estado_validacion == "PENDIENTE DE REVISIÓN HUMANA"
    assert res.bloqueo_duro_legal is False
    assert res.bloquea_asignacion is True
    assert res.verificacion_legal_limpia is False
    assert res.autoriza_operacion is False


@pytest.mark.asyncio
async def test_hard_block_firm_inhabilidad_and_falsedad_documental() -> None:
    fake = FakeCromaGateway(
        rues_by_nit={"900555666": _rues_activa(nit="900555666", last_renewed_year=2026)}
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        # 1) Inhabilidad legal aplicable, vigente, inequívoca y en firme -> RECHAZADO
        res_inh = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-INH",
                proveedor_documento="900555666",
                contexto=_contexto(modalidad="CONTRATACION_DIRECTA"),
            ).model_dump(),
        )
        val_inh_id = res_inh.json()["validacion_id"]

        verif_inh = await client.post(
            f"/api/control-previo/validaciones/{val_inh_id}/verificar-legal",
            json=VerificarLegalRequest(
                tiene_rup=False,
                hallazgos_legales=[
                    InhabilidadLegalInputDTO(
                        fuente_oficial_vigente=True,
                        identidad_inequivoca=True,
                        aplicable_al_regimen=True,
                        en_firme=True,
                        requiere_firmeza=True,
                        tipo_hallazgo="INHABILIDAD_LEGAL",
                        referencia_evidencia="SIRI-2026-00981",
                    )
                ],
            ).model_dump(),
        )
        assert verif_inh.status_code == 200
        body_inh = verif_inh.json()
        assert body_inh["estado_validacion"] == "RECHAZADO"
        assert body_inh["bloqueo_duro_legal"] is True
        assert body_inh["bloquea_asignacion"] is True
        assert body_inh["verificacion_legal_limpia"] is False
        assert body_inh["autoriza_operacion"] is False

        # 2) Falsedad documental confirmada sin evidencia_falsedad_ref -> 422
        res_fal = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-FAL",
                proveedor_documento="900555666",
                contexto=_contexto(modalidad="CONTRATACION_DIRECTA"),
            ).model_dump(),
        )
        val_fal_id = res_fal.json()["validacion_id"]

        verif_fal_422 = await client.post(
            f"/api/control-previo/validaciones/{val_fal_id}/verificar-legal",
            json=VerificarLegalRequest(
                tiene_rup=False,
                falsedad_documental_confirmada=True,
                evidencia_falsedad_ref="   ",
            ).model_dump(),
        )
        assert verif_fal_422.status_code == 422

        # 3) Falsedad documental confirmada con evidencia_falsedad_ref -> RECHAZADO
        verif_fal_ok = await client.post(
            f"/api/control-previo/validaciones/{val_fal_id}/verificar-legal",
            json=VerificarLegalRequest(
                tiene_rup=False,
                falsedad_documental_confirmada=True,
                evidencia_falsedad_ref="ACTA-PERITAJE-DOC-2026-44",
            ).model_dump(),
        )
        assert verif_fal_ok.status_code == 200
        body_fal = verif_fal_ok.json()
        assert body_fal["estado_validacion"] == "RECHAZADO"
        assert body_fal["bloqueo_duro_legal"] is True
        assert body_fal["bloquea_asignacion"] is True
        assert body_fal["autoriza_operacion"] is False


@pytest.mark.asyncio
async def test_scope_never_authorizes_preserves_bitacora_history_and_404_on_missing_id() -> None:
    fake = FakeCromaGateway(
        rues_by_nit={"900666777": _rues_activa(nit="900666777", last_renewed_year=2026)}
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        # 1) 404 si validacion_id no existe
        res_404 = await client.post(
            "/api/control-previo/validaciones/VAL-INEXISTENTE/verificar-legal",
            json=VerificarLegalRequest(tiene_rup=True).model_dump(),
        )
        assert res_404.status_code == 404

        # 2) Flujo completo conservando historial previo en BitacoraAuditable
        res_init = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-HIST",
                proveedor_documento="900666777",
                contexto=_contexto(
                    modalidad="CONTRATACION_DIRECTA",
                    regimen_declarado="SIN_DETERMINAR",
                    fundamento_regimen=None,
                ),
            ).model_dump(),
        )
        assert res_init.status_code == 201
        val_id = res_init.json()["validacion_id"]
        assert res_init.json()["autoriza_operacion"] is False

        res_reg = await client.post(
            f"/api/control-previo/validaciones/{val_id}/resolver-regimen",
            json=ResolverRegimenRequest(
                responsable="Coordinador Control Previo",
                regimen_aplicable="LEY_80_ESTATUTO_GENERAL",
                fundamento="Ley 80 de 1993 Art. 42",
                motivo="Urgencia manifiesta declarada",
                evidencia_ref="DEC-URG-2026-09",
            ).model_dump(),
        )
        assert res_reg.status_code == 200
        assert res_reg.json()["autoriza_operacion"] is False

        res_verif = await client.post(
            f"/api/control-previo/validaciones/{val_id}/verificar-legal",
            json=VerificarLegalRequest(tiene_rup=False).model_dump(),
        )
        assert res_verif.status_code == 200
        body_verif = res_verif.json()
        assert body_verif["autoriza_operacion"] is False
        assert body_verif["verificacion_legal_limpia"] is True
        assert len(body_verif["bitacora_seqs"]) == 3

        res_bitacora = await client.get("/api/control-previo/bitacora")
        assert res_bitacora.status_code == 200
        entradas = [e for e in res_bitacora.json() if e["validacion_id"] == val_id]
        assert [e["tipo_evento"] for e in entradas] == [
            "INICIO_VALIDACION_REGIMEN",
            "RESOLUCION_HUMANA_REGIMEN",
            "VERIFICACION_IDENTIDAD_Y_LEGAL",
        ]
        assert entradas[1]["prev_hash"] == entradas[0]["hash"]
        assert entradas[2]["prev_hash"] == entradas[1]["hash"]
