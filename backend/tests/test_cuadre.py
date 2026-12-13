from __future__ import annotations

from datetime import date

import httpx
import pytest

from govtech_api.actores import ActorRepository, ActorService
from govtech_api.actores_schemas import AprobarCompromisoRequest, CargarCompromisoRequest, DocumentoSoporteDTO, RegistrarActorRequest
from govtech_api.asignaciones import AsignacionRepository, AsignacionService
from govtech_api.asignaciones_schemas import SolicitarAsignacionRequest
from govtech_api.control_previo import ControlPrevioService
from govtech_api.control_previo_schemas import (
    ContextoOperacionDTO,
    CrearValidacionRequest,
    EvaluarTrayectoriaRequest,
    VerificarLegalRequest,
)
from govtech_api.cuadre import CuadreService, ExcepcionCuadreRepository
from govtech_api.factura_verificacion import ReferenciaSecopDTO, ResultadoDianDTO, VerificacionExternaError
from govtech_api.facturas import FacturaRepository, FacturaService
from govtech_api.main import create_app
from govtech_api.rubros import RubroRepository, RubroService
from govtech_api.rubros_schemas import CrearRubroRequest
from tests.test_control_previo_trayectoria import _crear_y_verificar_legal_limpia, _politica_req, _rues_activa
from tests.test_emergencia_procesos import FakeCromaGateway

EMERGENCIA_ID = "EMG-2026-CHOCO"
CUFE_OK = "D" * 96
CONCEPTO = "suministro de agua potable"
HOY = date(2026, 12, 12)


class FakeFacturaVerificacionGateway:
    """Mismo patrón que FakeCromaGateway: dicts por clave, con Exception para simular una falla."""

    def __init__(self, dian_por_cufe=None, secop_por_concepto=None) -> None:  # type: ignore[no-untyped-def]
        self.dian_por_cufe = dian_por_cufe or {}
        self.secop_por_concepto = secop_por_concepto or {}

    async def verificar_dian(self, cufe: str) -> ResultadoDianDTO:
        resultado = self.dian_por_cufe.get(cufe.strip().upper())
        if resultado is None:
            raise VerificacionExternaError(f"DIAN no tiene registro simulado del CUFE '{cufe}'.")
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    async def consultar_referencia_secop(self, concepto: str) -> ReferenciaSecopDTO:
        referencia = self.secop_por_concepto.get(concepto.strip().lower())
        if referencia is None:
            raise VerificacionExternaError(f"SECOP no tiene referencia simulada para '{concepto}'.")
        if isinstance(referencia, Exception):
            raise referencia
        return referencia


def _gateway_feliz() -> FakeFacturaVerificacionGateway:
    return FakeFacturaVerificacionGateway(
        dian_por_cufe={CUFE_OK: ResultadoDianDTO(cufe=CUFE_OK, estado="CONFIRMADO", valor_dian_cop=50_000_000)},
        secop_por_concepto={
            CONCEPTO: ReferenciaSecopDTO(
                concepto=CONCEPTO,
                referencia_precio_cop=45_000_000,
                cupo_restante_cop=100_000_000,
                tope_maximo_cop=200_000_000,
                contrato_existe=True,
            )
        },
    )


def _app(gateway: FakeFacturaVerificacionGateway | None = None) -> httpx.ASGITransport:
    app = create_app(
        croma_gateway=FakeCromaGateway(
            rues_by_nit={"900123456": _rues_activa()},
            secop_profiles={"900123456": {"found": True, "as_contractor": {"contracts": 5}}},
        ),
        today=HOY,
        actor_db_path=":memory:",
        rubro_db_path=":memory:",
        asignacion_db_path=":memory:",
        factura_db_path=":memory:",
        cuadre_db_path=":memory:",
        factura_verificacion_gateway=gateway or _gateway_feliz(),
    )
    return httpx.ASGITransport(app=app)


async def _registrar_actor_con_bolsa(client: httpx.AsyncClient, *, monto: int = 500_000_000_000) -> str:
    res_actor = await client.post(
        "/api/actores",
        json={
            "emergencia_id": EMERGENCIA_ID,
            "nombre": "Alcaldía de Quibdó",
            "tipo": "PUBLICO",
            "identificador": "891680000-1",
            "perfil_institucional": "Entidad territorial ejecutora de recursos de la Emergencia.",
            "responsable": "Secretaría de Hacienda",
        },
    )
    actor_id = res_actor.json()["actor_id"]
    res_compromiso = await client.post(
        f"/api/actores/{actor_id}/compromisos",
        json={
            "monto": monto,
            "moneda": "COP",
            "documento_soporte": {"tipo": "CDP", "referencia": "CDP-2026-0042"},
            "cargado_por": "Tesorero Municipal",
        },
    )
    compromiso_id = res_compromiso.json()["compromiso_id"]
    await client.post(
        f"/api/actores/compromisos/{compromiso_id}/aprobar",
        json={"aprobado_por": "Secretaria de Hacienda"},
    )
    return actor_id


async def _crear_rubro(client: httpx.AsyncClient, *, codigo: str = "RUB-AGUA", porcentaje_pb: int = 2500) -> None:
    res = await client.post(
        "/api/rubros",
        json={
            "emergencia_id": EMERGENCIA_ID,
            "codigo": codigo,
            "nombre": codigo,
            "porcentaje_pb": porcentaje_pb,
            "responsable": "Coordinador",
        },
    )
    assert res.status_code == 201, res.text


async def _crear_asignacion(
    client: httpx.AsyncClient, actor_id: str, *, monto: int = 50_000_000, rubro_codigo: str = "RUB-AGUA"
) -> str:
    await client.post("/api/control-previo/politicas-tope", json=_politica_req().model_dump())
    validacion_id = await _crear_y_verificar_legal_limpia(client)
    await client.post(
        f"/api/control-previo/validaciones/{validacion_id}/evaluar-trayectoria",
        json=EvaluarTrayectoriaRequest().model_dump(),
    )
    res_asig = await client.post(
        "/api/asignaciones",
        json={
            "emergencia_id": EMERGENCIA_ID,
            "actor_id": actor_id,
            "validacion_id": validacion_id,
            "rubro_codigo": rubro_codigo,
            "municipio": "Quibdó",
            "monto": monto,
            "proposito": "Suministro de agua potable",
            "responsable": "Actor",
        },
    )
    assert res_asig.status_code == 201, res_asig.text
    return str(res_asig.json()["asignacion_id"])


def _factura_payload(asignacion_id: str, *, monto: int, cufe: str = CUFE_OK, numero: str = "FE-001") -> dict[str, object]:
    return {
        "asignacion_id": asignacion_id,
        "cufe": cufe,
        "numero_factura": numero,
        "nit_emisor": "900555666",
        "monto": monto,
        "fecha_emision": "2026-12-10",
        "concepto": CONCEPTO,
        "cargado_por": "Proveedor",
    }


def _constancia_payload(
    asignacion_id: str, *, monto_recibido_cop: int, entrega_parcial: bool = False
) -> dict[str, object]:
    return {
        "asignacion_id": asignacion_id,
        "cantidad_entregada": "Suministro parcial" if entrega_parcial else "Suministro completo",
        "monto_recibido_cop": monto_recibido_cop,
        "fecha_entrega": "2026-12-11",
        "estado_bienes": "En buen estado",
        "municipio": "Quibdó",
        "entrega_parcial": entrega_parcial,
        "responsable_en_terreno": "Interventor de obra",
        "aprobado_por_responsable_en_terreno": True,
        "registrado_por": "Actor",
    }


@pytest.mark.asyncio
async def test_cuadre_perfecto_habilita_autorizacion_de_giro() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client)
        asignacion_id = await _crear_asignacion(client, actor_id, monto=50_000_000)
        await client.post("/api/facturas", json=_factura_payload(asignacion_id, monto=50_000_000))
        await client.post(
            "/api/facturas/constancias-recibido",
            json=_constancia_payload(asignacion_id, monto_recibido_cop=50_000_000),
        )

        res = await client.get(f"/api/cuadre/asignaciones/{asignacion_id}")
        assert res.status_code == 200, res.text
        cuadre = res.json()
        assert cuadre["bloqueos_duros"] == []
        assert cuadre["alertas_preventivas"] == []
        assert cuadre["autorizacion_giro_habilitada"] is True
        assert all(c["estado"] == "CUMPLE" for c in cuadre["condiciones"])


@pytest.mark.asyncio
async def test_condicion_1_facturado_supera_asignado_es_bloqueo_duro() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client)
        asignacion_id = await _crear_asignacion(client, actor_id, monto=50_000_000)
        # Dos facturas (CUFEs distintos, sin duplicidad) que en total superan lo asignado.
        await client.post("/api/facturas", json=_factura_payload(asignacion_id, monto=50_000_000, cufe=CUFE_OK, numero="FE-001"))
        await client.post("/api/facturas", json=_factura_payload(asignacion_id, monto=20_000_000, cufe="E" * 96, numero="FE-002"))

        res = await client.get(f"/api/cuadre/asignaciones/{asignacion_id}")
        assert res.status_code == 200, res.text
        cuadre = res.json()
        assert "facturado_no_supera_asignado" in cuadre["bloqueos_duros"]
        assert cuadre["autorizacion_giro_habilitada"] is False


def _servicios_directos() -> tuple[
    ActorService, dict[str, int], RubroService, ControlPrevioService, AsignacionService, FacturaService, CuadreService
]:
    """Construye el stack completo directo en Python (sin HTTP), con una Bolsa Total controlable,
    para forzar un Rubro SOBRE_TOPE — algo que una reasignación directa del Coordinador nunca puede
    causar por sí misma (ADR-0001), solo una reducción real de la Bolsa Total.

    Mismo motivo que test_rubros_calculo.py para evitar HTTP, pero a mayor escala: ahí solo hace
    falta RubroRepository + RubroService; Cuadre depende en cadena de Actor, Rubro, Control Previo,
    Asignación y Factura, así que hay que tenerlos los seis. Si create_app() cambia cómo los conecta,
    este helper hay que actualizarlo a mano — no hay otro test en el repo que replique tanto cableado."""
    bolsa_actual = {"valor": 500_000_000_000}

    actores = ActorService(repo=ActorRepository.conectar(":memory:"), today=lambda: HOY)
    rubros = RubroService(
        repo=RubroRepository.conectar(":memory:"), obtener_bolsa_total=lambda _e: bolsa_actual["valor"], today=lambda: HOY
    )
    control_previo = ControlPrevioService(
        croma_gateway=FakeCromaGateway(
            rues_by_nit={"900123456": _rues_activa()},
            secop_profiles={"900123456": {"found": True, "as_contractor": {"contracts": 5}}},
        ),
        today=lambda: HOY,
    )
    asignaciones = AsignacionService(
        repo=AsignacionRepository.conectar(":memory:"),
        resolve_actor_service=lambda: actores,
        resolve_rubro_service=lambda: rubros,
        resolve_control_previo_service=lambda: control_previo,
        today=lambda: HOY,
    )
    facturas = FacturaService(
        repo=FacturaRepository.conectar(":memory:"),
        resolve_asignacion_service=lambda: asignaciones,
        gateway=_gateway_feliz(),
        today=lambda: HOY,
    )
    cuadre = CuadreService(
        excepcion_repo=ExcepcionCuadreRepository.conectar(":memory:"),
        resolve_asignacion_service=lambda: asignaciones,
        resolve_rubro_service=lambda: rubros,
        resolve_factura_service=lambda: facturas,
        today=lambda: HOY,
    )
    return actores, bolsa_actual, rubros, control_previo, asignaciones, facturas, cuadre


async def _validacion_validada_directo(control_previo: ControlPrevioService) -> str:
    """Mismo flujo que _crear_y_verificar_legal_limpia + evaluar-trayectoria, pero contra el
    servicio directamente (sin HTTP): política de tope vigente, RUES activa, SECOP con contratos
    suficientes -> VALIDADO."""
    control_previo.registrar_politica_tope(_politica_req())
    validacion = control_previo.iniciar_validacion(
        CrearValidacionRequest(
            proveedor_id="PROV-01",
            proveedor_documento="NIT 900123456",
            contexto=ContextoOperacionDTO(
                emergencia_id=EMERGENCIA_ID,
                actor_id="ACT-ALC-001",
                actor_tipo="PUBLICO",
                origen_fondos="PUBLICO",
                proposito_gasto="Suministro de agua potable y rehabilitación de acueducto",
                rubro_id="RUB-AGUA",
                modalidad="CONTRATACION_DIRECTA",
                regimen_declarado="LEY_80_ESTATUTO_GENERAL",
                fundamento_regimen="Ley 80 de 1993 Art. 42 - Urgencia Manifiesta",
            ),
        )
    )
    await control_previo.verificar_identidad_y_requisitos_legales(
        validacion.validacion_id, VerificarLegalRequest(tiene_rup=False)
    )
    validada = await control_previo.evaluar_trayectoria_y_senales(
        validacion.validacion_id, EvaluarTrayectoriaRequest()
    )
    assert validada.estado_validacion == "VALIDADO", validada
    return validacion.validacion_id


@pytest.mark.asyncio
async def test_condicion_2_rubro_sobre_tope_es_bloqueo_duro() -> None:
    actores, bolsa_actual, rubros, control_previo, asignaciones, facturas, cuadre = _servicios_directos()

    actor = actores.registrar_actor(
        RegistrarActorRequest(
            emergencia_id=EMERGENCIA_ID,
            nombre="Alcaldía de Quibdó",
            tipo="PUBLICO",
            identificador="891680000-1",
            perfil_institucional="Entidad territorial ejecutora de recursos de la Emergencia.",
            responsable="Secretaría de Hacienda",
        )
    )
    compromiso = actores.cargar_compromiso(
        actor.actor_id,
        CargarCompromisoRequest(
            monto=500_000_000_000,
            moneda="COP",
            documento_soporte=DocumentoSoporteDTO(tipo="CDP", referencia="CDP-2026-0042"),
            cargado_por="Tesorero Municipal",
        ),
    )
    actores.aprobar_compromiso(compromiso.compromiso_id, AprobarCompromisoRequest(aprobado_por="Secretaria de Hacienda"))

    rubros.crear_rubro(
        CrearRubroRequest(
            emergencia_id=EMERGENCIA_ID,
            codigo="RUB-AGUA",
            nombre="Agua",
            porcentaje_pb=1000,  # tope inicial 50.000.000.000, cabe el asignado de 40.000.000.000
            responsable="Coordinador",
        )
    )

    validacion_id = await _validacion_validada_directo(control_previo)
    asignacion = asignaciones.solicitar_asignacion(
        SolicitarAsignacionRequest(
            emergencia_id=EMERGENCIA_ID,
            actor_id=actor.actor_id,
            validacion_id=validacion_id,
            rubro_codigo="RUB-AGUA",
            municipio="Quibdó",
            monto=40_000_000_000,
            proposito="Suministro de agua potable",
            responsable="Actor",
        )
    )

    # La Bolsa Total baja: el tope de RUB-AGUA (10 % de 200.000M = 20.000M) queda por debajo de lo
    # ya asignado (40.000M) -> SOBRE_TOPE, sin que nadie lo haya pedido directamente (ADR-0001).
    bolsa_actual["valor"] = 200_000_000_000
    assert rubros.obtener_rubro(EMERGENCIA_ID, "RUB-AGUA").estado == "SOBRE_TOPE"

    resultado = cuadre.evaluar_cuadre(asignacion.asignacion_id)
    assert "asignado_respeta_tope_rubro" in resultado.bloqueos_duros
    assert resultado.autorizacion_giro_habilitada is False


@pytest.mark.asyncio
async def test_condicion_3_recibido_no_coincide_con_facturado_dian_es_alerta_preventiva() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client)
        asignacion_id = await _crear_asignacion(client, actor_id, monto=50_000_000)
        await client.post("/api/facturas", json=_factura_payload(asignacion_id, monto=50_000_000))
        # Constancia por un monto distinto al facturado: la condición 3 no coincide.
        await client.post(
            "/api/facturas/constancias-recibido",
            json=_constancia_payload(asignacion_id, monto_recibido_cop=30_000_000, entrega_parcial=True),
        )

        res = await client.get(f"/api/cuadre/asignaciones/{asignacion_id}")
        assert res.status_code == 200, res.text
        cuadre = res.json()
        assert "recibido_coincide_con_facturado_dian" in cuadre["alertas_preventivas"]
        assert cuadre["bloqueos_duros"] == []
        assert cuadre["autorizacion_giro_habilitada"] is False


@pytest.mark.asyncio
async def test_condicion_4_autorizado_supera_recibido_es_alerta_preventiva() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client)
        # Nada facturado ni recibido todavía: lo autorizado (50.000.000, el monto asignado) supera
        # lo recibido en terreno (0).
        asignacion_id = await _crear_asignacion(client, actor_id, monto=50_000_000)

        res = await client.get(f"/api/cuadre/asignaciones/{asignacion_id}")
        assert res.status_code == 200, res.text
        cuadre = res.json()
        assert "autorizado_no_supera_recibido" in cuadre["alertas_preventivas"]
        assert cuadre["autorizacion_giro_habilitada"] is False


@pytest.mark.asyncio
async def test_excepcion_habilita_autorizacion_de_giro_pero_nunca_sobre_bloqueo_duro() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client)
        asignacion_id = await _crear_asignacion(client, actor_id, monto=50_000_000)
        await client.post("/api/facturas", json=_factura_payload(asignacion_id, monto=50_000_000))
        await client.post(
            "/api/facturas/constancias-recibido",
            json=_constancia_payload(asignacion_id, monto_recibido_cop=30_000_000, entrega_parcial=True),
        )

        res_exc = await client.post(
            f"/api/cuadre/asignaciones/{asignacion_id}/excepcion",
            json={
                "justificacion": "Entrega parcial verificada en terreno, resto en tránsito",
                "actor_responsable": "Secretaria de Hacienda",
                "coordinador_responsable": "Coordinador de la Emergencia",
            },
        )
        assert res_exc.status_code == 200, res_exc.text

        res = await client.get(f"/api/cuadre/asignaciones/{asignacion_id}")
        cuadre = res.json()
        assert cuadre["excepcion"] is not None
        assert cuadre["autorizacion_giro_habilitada"] is True


@pytest.mark.asyncio
async def test_no_se_puede_registrar_excepcion_mientras_haya_bloqueo_duro() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client)
        asignacion_id = await _crear_asignacion(client, actor_id, monto=50_000_000)
        await client.post("/api/facturas", json=_factura_payload(asignacion_id, monto=50_000_000, cufe=CUFE_OK, numero="FE-001"))
        await client.post("/api/facturas", json=_factura_payload(asignacion_id, monto=20_000_000, cufe="E" * 96, numero="FE-002"))

        res_exc = await client.post(
            f"/api/cuadre/asignaciones/{asignacion_id}/excepcion",
            json={
                "justificacion": "Intento de excepción sobre un bloqueo duro",
                "actor_responsable": "Secretaria de Hacienda",
                "coordinador_responsable": "Coordinador de la Emergencia",
            },
        )
        assert res_exc.status_code == 422
        assert "Bloqueos Duros" in res_exc.json()["detail"]


@pytest.mark.asyncio
async def test_evaluacion_de_cuadre_por_rubro_resume_las_operaciones() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client)
        asignacion_id = await _crear_asignacion(client, actor_id, monto=50_000_000)
        await client.post("/api/facturas", json=_factura_payload(asignacion_id, monto=50_000_000))
        await client.post(
            "/api/facturas/constancias-recibido",
            json=_constancia_payload(asignacion_id, monto_recibido_cop=50_000_000),
        )

        res = await client.get("/api/cuadre/rubros/RUB-AGUA", params={"emergencia_id": EMERGENCIA_ID})
        assert res.status_code == 200, res.text
        resumen = res.json()
        assert resumen["total_operaciones"] == 1
        assert resumen["operaciones_en_regla"] == 1
        assert resumen["operaciones_con_alerta"] == 0
        assert resumen["operaciones_bloqueadas"] == 0


@pytest.mark.asyncio
async def test_eventos_de_cuadre_quedan_en_la_bitacora_unificada() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client)
        asignacion_id = await _crear_asignacion(client, actor_id, monto=50_000_000)
        await client.get(f"/api/cuadre/asignaciones/{asignacion_id}")

        res = await client.get("/api/bitacora", params={"origen": "PLATAFORMA"})
        tipos = {entrada["tipo_evento"] for entrada in res.json()["entradas"]}
        assert "CUADRE_EVALUADO" in tipos
