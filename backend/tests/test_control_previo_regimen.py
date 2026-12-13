from __future__ import annotations

from datetime import date

import httpx
import pytest

from govtech_api.bitacora import GENESIS_HASH, BitacoraAuditable
from govtech_api.control_previo import ControlPrevioService
from govtech_api.control_previo_schemas import (
    ActorTipo,
    ContextoOperacionDTO,
    CrearValidacionRequest,
    ModalidadContratacion,
    OrigenFondos,
    RegimenContractual,
    ResolverRegimenRequest,
)
from govtech_api.main import create_app
from tests.test_emergencia_procesos import FakeCromaGateway


def _contexto(
    *,
    emergencia_id: str = "EMG-2026-CHOCO",
    actor_id: str = "ACT-ALC-001",
    actor_tipo: ActorTipo = "PUBLICO",
    origen_fondos: OrigenFondos = "PUBLICO",
    proposito_gasto: str = "Rehabilitación de acueducto veredal",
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


@pytest.mark.asyncio
async def test_valid_coherent_regime_defines_rules_never_authorizes_and_logs_bitacora() -> None:
    app = create_app(croma_gateway=FakeCromaGateway(), today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        # Caso A: Contratación directa Ley 80 -> exenta de RUP, no requiere renovación RUES vigente
        payload_directa = CrearValidacionRequest(
            proveedor_id="PROV-001",
            proveedor_documento="900111222",
            responsable="Ordenador del Gasto",
            contexto=_contexto(
                actor_id="ACT-ALC-001",
                actor_tipo="PUBLICO",
                origen_fondos="PUBLICO",
                modalidad="CONTRATACION_DIRECTA",
                regimen_declarado="LEY_80_ESTATUTO_GENERAL",
                fundamento_regimen="Decreto 1082 de 2015 / Urgencia Manifiesta",
            ),
        )
        res_directa = await client.post(
            "/api/control-previo/validaciones",
            json=payload_directa.model_dump(),
        )
        assert res_directa.status_code == 201
        directa = res_directa.json()

        assert directa["contexto"]["actor_id"] == "ACT-ALC-001"
        assert directa["contexto"]["actor_tipo"] == "PUBLICO"
        assert directa["contexto"]["origen_fondos"] == "PUBLICO"
        assert directa["contexto"]["proposito_gasto"] == "Rehabilitación de acueducto veredal"
        assert directa["contexto"]["rubro_id"] == "RUB-AGUA"
        assert directa["contexto"]["modalidad"] == "CONTRATACION_DIRECTA"
        assert directa["contexto"]["regimen_declarado"] == "LEY_80_ESTATUTO_GENERAL"
        assert (
            directa["contexto"]["fundamento_regimen"]
            == "Decreto 1082 de 2015 / Urgencia Manifiesta"
        )

        assert directa["estado_regimen"] == "DEFINIDO"
        assert directa["regimen_aplicable"] == "LEY_80_ESTATUTO_GENERAL"
        assert directa["exento_rup"] is True
        assert directa["requiere_renovacion_rues_vigente"] is False
        assert directa["autoriza_operacion"] is False
        assert len(directa["bitacora_seqs"]) == 1

        # Caso B: Licitación Pública Ley 80 -> requiere RUP y renovación RUES vigente
        payload_licitacion = CrearValidacionRequest(
            proveedor_id="PROV-002",
            proveedor_documento="900333444",
            responsable="Comité Evaluador",
            contexto=_contexto(
                actor_id="ACT-GOB-002",
                actor_tipo="PUBLICO",
                origen_fondos="PUBLICO",
                modalidad="LICITACION_PUBLICA",
                regimen_declarado="LEY_80_ESTATUTO_GENERAL",
                fundamento_regimen="Ley 80 de 1993 Art. 30 - Licitación Pública",
            ),
        )
        res_lic = await client.post(
            "/api/control-previo/validaciones",
            json=payload_licitacion.model_dump(),
        )
        assert res_lic.status_code == 201
        lic = res_lic.json()

        assert lic["estado_regimen"] == "DEFINIDO"
        assert lic["regimen_aplicable"] == "LEY_80_ESTATUTO_GENERAL"
        assert lic["exento_rup"] is False
        assert lic["requiere_renovacion_rues_vigente"] is True
        assert lic["autoriza_operacion"] is False
        assert len(lic["bitacora_seqs"]) == 1

        # Verificar bitácora expuesta por API
        res_bitacora = await client.get("/api/control-previo/bitacora")
        assert res_bitacora.status_code == 200
        entradas = res_bitacora.json()
        assert len(entradas) == 2
        assert entradas[0]["validacion_id"] == directa["validacion_id"]
        assert entradas[0]["tipo_evento"] == "INICIO_VALIDACION_REGIMEN"
        assert entradas[1]["validacion_id"] == lic["validacion_id"]

        # Verificar consulta individual
        res_get = await client.get(f"/api/control-previo/validaciones/{directa['validacion_id']}")
        assert res_get.status_code == 200
        assert res_get.json()["validacion_id"] == directa["validacion_id"]

        res_not_found = await client.get("/api/control-previo/validaciones/VAL-NOEXISTE")
        assert res_not_found.status_code == 404


@pytest.mark.parametrize(
    ("regimen_declarado", "fundamento_regimen"),
    [
        (None, "Algun fundamento"),
        ("SIN_DETERMINAR", "Algun fundamento"),
        ("LEY_80_ESTATUTO_GENERAL", None),
        ("LEY_80_ESTATUTO_GENERAL", "   "),
    ],
)
def test_missing_regime_or_fundamento_stays_sin_resolver_and_blocks_assignment(
    regimen_declarado: RegimenContractual | None,
    fundamento_regimen: str | None,
) -> None:
    service = ControlPrevioService(
        croma_gateway=FakeCromaGateway(),
        today=lambda: date(2026, 12, 12),
    )

    validacion = service.iniciar_validacion(
        CrearValidacionRequest(
            proveedor_id="PROV-010",
            proveedor_documento="800555666",
            contexto=_contexto(
                regimen_declarado=regimen_declarado,
                fundamento_regimen=fundamento_regimen,
            ),
        )
    )

    assert validacion.estado_regimen == "SIN_RESOLVER"
    assert validacion.regimen_aplicable == "SIN_DETERMINAR"
    assert validacion.estado_validacion == "PENDIENTE DE REVISIÓN HUMANA"
    assert validacion.estado_validacion not in {"VALIDADO", "RECHAZADO"}
    assert validacion.bloquea_asignacion is True
    assert validacion.autoriza_operacion is False
    assert len(validacion.motivos_pendientes) >= 2


@pytest.mark.parametrize(
    ("actor_tipo", "origen_fondos", "modalidad", "regimen_declarado"),
    [
        ("PUBLICO", "PUBLICO", "CONTRATACION_DIRECTA", "DERECHO_PRIVADO_NO_ESTATAL"),
        ("PRIVADO", "PRIVADO", "CONTRATACION_DIRECTA", "LEY_80_ESTATUTO_GENERAL"),
        ("ONG", "COOPERACION", "DERECHO_PRIVADO_EMERGENCIA", "LEY_80_ESTATUTO_GENERAL"),
        ("PUBLICO", "PUBLICO", "DERECHO_PRIVADO_EMERGENCIA", "LEY_80_ESTATUTO_GENERAL"),
        ("PATRIMONIO_AUTONOMO", "MIXTO", "LICITACION_PUBLICA", "LEY_1523_DERECHO_PRIVADO"),
    ],
)
def test_contradictory_regime_marks_contradictorio_and_blocks_assignment(
    actor_tipo: ActorTipo,
    origen_fondos: OrigenFondos,
    modalidad: ModalidadContratacion,
    regimen_declarado: RegimenContractual,
) -> None:
    service = ControlPrevioService(
        croma_gateway=FakeCromaGateway(),
        today=lambda: date(2026, 12, 12),
    )

    validacion = service.iniciar_validacion(
        CrearValidacionRequest(
            proveedor_id="PROV-020",
            proveedor_documento="800777888",
            contexto=_contexto(
                actor_tipo=actor_tipo,
                origen_fondos=origen_fondos,
                modalidad=modalidad,
                regimen_declarado=regimen_declarado,
                fundamento_regimen="Declaración del actor",
            ),
        )
    )

    assert validacion.estado_regimen == "CONTRADICTORIO"
    assert validacion.regimen_aplicable == "SIN_DETERMINAR"
    assert validacion.estado_validacion == "PENDIENTE DE REVISIÓN HUMANA"
    assert validacion.bloquea_asignacion is True
    assert validacion.autoriza_operacion is False
    assert any("Contradicción de régimen" in m for m in validacion.motivos_pendientes)


@pytest.mark.asyncio
async def test_coordinator_human_resolution_preserves_history_updates_bitacora_and_validates_errors() -> None:
    app = create_app(croma_gateway=FakeCromaGateway(), today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        # Crear validación contradictoria
        create_res = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-030",
                proveedor_documento="900999000",
                contexto=_contexto(
                    actor_tipo="PUBLICO",
                    origen_fondos="PUBLICO",
                    modalidad="DERECHO_PRIVADO_EMERGENCIA",
                    regimen_declarado="LEY_80_ESTATUTO_GENERAL",
                    fundamento_regimen="Declarado erróneamente como Ley 80",
                ),
            ).model_dump(),
        )
        assert create_res.status_code == 201
        creada = create_res.json()
        validacion_id = creada["validacion_id"]
        assert creada["estado_regimen"] == "CONTRADICTORIO"
        assert creada["regimen_aplicable"] == "SIN_DETERMINAR"

        # 404 cuando validacion_id no existe
        res_404 = await client.post(
            "/api/control-previo/validaciones/VAL-INEXISTENTE/resolver-regimen",
            json=ResolverRegimenRequest(
                responsable="Coordinador Control Previo",
                regimen_aplicable="LEY_1523_DERECHO_PRIVADO",
                fundamento="Art. 66 Ley 1523 de 2012",
                motivo="Corrección de régimen por declaratoria de calamidad",
                evidencia_ref="ACTA-CP-2026-01",
            ).model_dump(),
        )
        assert res_404.status_code == 404

        # 422 cuando el nuevo régimen sigue siendo contradictorio
        res_422_contradictorio = await client.post(
            f"/api/control-previo/validaciones/{validacion_id}/resolver-regimen",
            json=ResolverRegimenRequest(
                responsable="Coordinador Control Previo",
                regimen_aplicable="LEY_80_ESTATUTO_GENERAL",
                fundamento="Insistencia en Ley 80",
                motivo="Intento inválido con modalidad DERECHO_PRIVADO_EMERGENCIA",
                evidencia_ref="ACTA-CP-2026-02",
            ).model_dump(),
        )
        assert res_422_contradictorio.status_code == 422

        # 422 cuando falta evidencia_ref
        res_422_sin_evidencia = await client.post(
            f"/api/control-previo/validaciones/{validacion_id}/resolver-regimen",
            json=ResolverRegimenRequest(
                responsable="Coordinador Control Previo",
                regimen_aplicable="LEY_1523_DERECHO_PRIVADO",
                fundamento="Art. 66 Ley 1523 de 2012",
                motivo="Falta evidencia",
                evidencia_ref="   ",
            ).model_dump(),
        )
        assert res_422_sin_evidencia.status_code == 422

        # Resolución humana válida por el Coordinador
        res_ok = await client.post(
            f"/api/control-previo/validaciones/{validacion_id}/resolver-regimen",
            json=ResolverRegimenRequest(
                responsable="Coordinador Control Previo",
                regimen_aplicable="LEY_1523_DERECHO_PRIVADO",
                fundamento="Art. 66 Ley 1523 de 2012 - Régimen especial de calamidad",
                motivo="Se corrige el régimen aplicable tras revisar acto de declaratoria",
                evidencia_ref="ACTA-CP-2026-03",
                fecha="2026-12-12",
            ).model_dump(),
        )
        assert res_ok.status_code == 200
        resuelta = res_ok.json()

        assert resuelta["estado_regimen"] == "DEFINIDO"
        assert resuelta["regimen_aplicable"] == "LEY_1523_DERECHO_PRIVADO"
        assert resuelta["exento_rup"] is True
        assert resuelta["requiere_renovacion_rues_vigente"] is False
        assert resuelta["autoriza_operacion"] is False
        assert resuelta["estado_validacion"] == "PENDIENTE DE REVISIÓN HUMANA"
        assert resuelta["bloquea_asignacion"] is True

        # Historial preserva estado y régimen previos sin sobrescribir
        assert len(resuelta["historial_resoluciones"]) == 1
        registro = resuelta["historial_resoluciones"][0]
        assert registro["etapa"] == "REGIMEN_CONTRACTUAL"
        assert registro["estado_previo"] == "CONTRADICTORIO"
        assert registro["regimen_previo"] == "SIN_DETERMINAR"
        assert registro["nuevo_estado"] == "DEFINIDO"
        assert registro["regimen_nuevo"] == "LEY_1523_DERECHO_PRIVADO"
        assert registro["responsable"] == "Coordinador Control Previo"
        assert registro["motivo"] == "Se corrige el régimen aplicable tras revisar acto de declaratoria"
        assert registro["evidencia_ref"] == "ACTA-CP-2026-03"
        assert registro["fecha"] == "2026-12-12"

        # Enlazada en BitacoraAuditable
        assert len(resuelta["bitacora_seqs"]) == 2
        res_bitacora = await client.get("/api/control-previo/bitacora")
        assert res_bitacora.status_code == 200
        entradas = res_bitacora.json()
        assert len(entradas) == 2
        assert entradas[1]["seq"] == resuelta["bitacora_seqs"][1]
        assert entradas[1]["tipo_evento"] == "RESOLUCION_HUMANA_REGIMEN"
        assert entradas[1]["evidencia_ref"] == "ACTA-CP-2026-03"
        assert entradas[1]["prev_hash"] == entradas[0]["hash"]


@pytest.mark.asyncio
async def test_bitacora_cryptographic_hash_chain_and_tamper_detection() -> None:
    app = create_app(croma_gateway=FakeCromaGateway(), today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        res_1 = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-101",
                proveedor_documento="900101101",
                contexto=_contexto(regimen_declarado=None, fundamento_regimen=None),
            ).model_dump(),
        )
        assert res_1.status_code == 201
        val_id = res_1.json()["validacion_id"]

        res_2 = await client.post(
            f"/api/control-previo/validaciones/{val_id}/resolver-regimen",
            json=ResolverRegimenRequest(
                responsable="Coordinador Control Previo",
                regimen_aplicable="LEY_80_ESTATUTO_GENERAL",
                fundamento="Urgencia Manifiesta",
                motivo="Se aporta fundamento faltante",
                evidencia_ref="RES-001",
            ).model_dump(),
        )
        assert res_2.status_code == 200

        res_bitacora = await client.get("/api/control-previo/bitacora")
        assert res_bitacora.status_code == 200
        entradas = res_bitacora.json()
        assert len(entradas) == 2
        assert entradas[0]["seq"] == 1
        assert entradas[0]["prev_hash"] == GENESIS_HASH
        assert entradas[1]["seq"] == 2
        assert entradas[1]["prev_hash"] == entradas[0]["hash"]
        assert entradas[1]["hash"] != entradas[0]["hash"]

    # Verificar integridad en ControlPrevioService y detección de manipulación en BitacoraAuditable
    service = ControlPrevioService(
        croma_gateway=FakeCromaGateway(),
        today=lambda: date(2026, 12, 12),
    )
    v = service.iniciar_validacion(
        CrearValidacionRequest(
            proveedor_id="PROV-201",
            proveedor_documento="900201201",
            contexto=_contexto(regimen_declarado="SIN_DETERMINAR", fundamento_regimen=None),
        )
    )
    service.resolver_regimen_humano(
        v.validacion_id,
        ResolverRegimenRequest(
            responsable="Coordinador",
            regimen_aplicable="LEY_80_ESTATUTO_GENERAL",
            fundamento="Ley 80 Art. 42",
            motivo="Resolución en servicio",
            evidencia_ref="ACTA-01",
        ),
    )
    assert service.verificar_integridad_bitacora() is True

    # Prueba directa de BitacoraAuditable ante alteración manual de una entrada
    bitacora = BitacoraAuditable()
    bitacora.registrar(
        fecha="2026-12-12",
        tipo_evento="INICIO_VALIDACION_REGIMEN",
        responsable="Actor",
        validacion_id="VAL-1",
        resumen="Inicio",
        evidencia_ref="DOC-1",
    )
    bitacora.registrar(
        fecha="2026-12-12",
        tipo_evento="RESOLUCION_HUMANA_REGIMEN",
        responsable="Coordinador",
        validacion_id="VAL-1",
        resumen="Resolución",
        evidencia_ref="ACTA-1",
    )
    assert bitacora.verificar_integridad() is True

    # Alterar manualmente la primera entrada (simulando manipulación)
    bitacora._entradas[0] = bitacora._entradas[0].model_copy(
        update={"resumen": "Resumen alterado fraudulentamente"}
    )
    assert bitacora.verificar_integridad() is False
