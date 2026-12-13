from __future__ import annotations

from datetime import date

import httpx
import pytest

from govtech_api.control_previo_schemas import EvaluarTrayectoriaRequest
from govtech_api.factura_verificacion import (
    FacturaVerificacionGateway,
    ReferenciaSecopDTO,
    ResultadoDianDTO,
    VerificacionExternaError,
)
from govtech_api.main import create_app
from tests.test_control_previo_trayectoria import _crear_y_verificar_legal_limpia, _politica_req, _rues_activa
from tests.test_emergencia_procesos import FakeCromaGateway

EMERGENCIA_ID = "EMG-2026-CHOCO"
CUFE_OK = "D" * 96
CUFE_FALLA = "F" * 96


class FakeFacturaVerificacionGateway:
    """Mismo patrón que FakeCromaGateway: dicts por clave, con Exception para simular una falla."""

    def __init__(
        self,
        dian_por_cufe: dict[str, ResultadoDianDTO | Exception] | None = None,
        secop_por_concepto: dict[str, ReferenciaSecopDTO | Exception] | None = None,
    ) -> None:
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
            "suministro de agua potable": ReferenciaSecopDTO(
                concepto="suministro de agua potable",
                referencia_precio_cop=45_000_000,
                cupo_restante_cop=100_000_000,
                tope_maximo_cop=200_000_000,
                contrato_existe=True,
            )
        },
    )


def _app(gateway: FacturaVerificacionGateway | None = None) -> httpx.ASGITransport:
    app = create_app(
        croma_gateway=FakeCromaGateway(
            rues_by_nit={"900123456": _rues_activa()},
            secop_profiles={"900123456": {"found": True, "as_contractor": {"contracts": 5}}},
        ),
        today=date(2026, 12, 12),
        actor_db_path=":memory:",
        rubro_db_path=":memory:",
        asignacion_db_path=":memory:",
        factura_db_path=":memory:",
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


async def _crear_asignacion(client: httpx.AsyncClient) -> str:
    """Actor + Rubro + Proveedor VALIDADO + Asignación aprobada por 50.000.000 COP."""
    actor_id = await _registrar_actor_con_bolsa(client)
    await client.post(
        "/api/rubros",
        json={
            "emergencia_id": EMERGENCIA_ID,
            "codigo": "RUB-AGUA",
            "nombre": "Agua y Saneamiento",
            "porcentaje_pb": 2500,
            "responsable": "Coordinador",
        },
    )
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
            "rubro_codigo": "RUB-AGUA",
            "municipio": "Quibdó",
            "monto": 50_000_000,
            "proposito": "Suministro de agua potable",
            "responsable": "Actor",
        },
    )
    assert res_asig.status_code == 201, res_asig.text
    return str(res_asig.json()["asignacion_id"])


def _factura_payload(
    asignacion_id: str, *, cufe: str = CUFE_OK, numero_factura: str = "FE-001", monto: int = 50_000_000
) -> dict[str, object]:
    return {
        "asignacion_id": asignacion_id,
        "cufe": cufe,
        "numero_factura": numero_factura,
        "nit_emisor": "900555666",
        "monto": monto,
        "fecha_emision": "2026-12-10",
        "concepto": "Suministro de agua potable",
        "cargado_por": "Proveedor",
    }


@pytest.mark.asyncio
async def test_cargar_factura_valida_queda_validada() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        asignacion_id = await _crear_asignacion(client)
        res = await client.post("/api/facturas", json=_factura_payload(asignacion_id))
        assert res.status_code == 201, res.text
        factura = res.json()
        assert factura["estado"] == "VALIDADA"
        assert factura["verificacion_dian"]["resultado"] == "CONFIRMADO"
        assert factura["verificacion_secop"]["resultado"] == "CONFIRMADO"


@pytest.mark.asyncio
async def test_cufe_repetido_en_otra_operacion_se_bloquea_como_duplicidad_confirmada() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        asignacion_1 = await _crear_asignacion(client)
        res1 = await client.post("/api/facturas", json=_factura_payload(asignacion_1, numero_factura="FE-001"))
        assert res1.status_code == 201

        asignacion_2 = await _crear_asignacion(client)
        res2 = await client.post(
            "/api/facturas", json=_factura_payload(asignacion_2, cufe=CUFE_OK, numero_factura="FE-002")
        )
        assert res2.status_code == 422
        assert "Duplicidad Confirmada" in res2.json()["detail"]


@pytest.mark.asyncio
async def test_misma_firma_documental_con_cufe_no_aplicable_tambien_se_bloquea() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        asignacion_1 = await _crear_asignacion(client)
        res1 = await client.post(
            "/api/facturas",
            json=_factura_payload(asignacion_1, cufe="NO_APLICABLE", numero_factura="FE-900"),
        )
        assert res1.status_code == 201
        assert res1.json()["verificacion_dian"]["resultado"] == "NO_APLICABLE"

        asignacion_2 = await _crear_asignacion(client)
        res2 = await client.post(
            "/api/facturas",
            json=_factura_payload(asignacion_2, cufe="NO_APLICABLE", numero_factura="FE-900"),
        )
        assert res2.status_code == 422
        assert "Duplicidad Confirmada" in res2.json()["detail"]


@pytest.mark.asyncio
async def test_fuente_dian_que_falla_deja_la_verificacion_pendiente_no_aprobada() -> None:
    gateway = FakeFacturaVerificacionGateway(
        dian_por_cufe={CUFE_FALLA: VerificacionExternaError("DIAN no respondió (simulado).")},
        secop_por_concepto=_gateway_feliz().secop_por_concepto,
    )
    async with httpx.AsyncClient(transport=_app(gateway), base_url="http://test") as client:
        asignacion_id = await _crear_asignacion(client)
        res = await client.post("/api/facturas", json=_factura_payload(asignacion_id, cufe=CUFE_FALLA))
        assert res.status_code == 201, res.text
        factura = res.json()
        assert factura["estado"] == "PENDIENTE_VERIFICACION"
        assert factura["verificacion_dian"]["resultado"] == "PENDIENTE"


@pytest.mark.asyncio
async def test_fuente_secop_que_falla_deja_la_verificacion_pendiente() -> None:
    gateway = FakeFacturaVerificacionGateway(
        dian_por_cufe=_gateway_feliz().dian_por_cufe,
        secop_por_concepto={},  # concepto desconocido -> SECOP "falla"
    )
    async with httpx.AsyncClient(transport=_app(gateway), base_url="http://test") as client:
        asignacion_id = await _crear_asignacion(client)
        res = await client.post("/api/facturas", json=_factura_payload(asignacion_id))
        assert res.status_code == 201, res.text
        factura = res.json()
        assert factura["estado"] == "PENDIENTE_VERIFICACION"
        assert factura["verificacion_secop"]["resultado"] == "PENDIENTE"


@pytest.mark.asyncio
async def test_factura_sobre_asignacion_no_aprobada_se_bloquea() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        asignacion_id = await _crear_asignacion(client)
        await client.post(
            f"/api/asignaciones/{asignacion_id}/cancelar",
            json={"motivo": "Se cancela para la prueba", "responsable": "Coordinador"},
        )
        res = await client.post("/api/facturas", json=_factura_payload(asignacion_id))
        assert res.status_code == 422
        assert "APROBADA" in res.json()["detail"]


@pytest.mark.asyncio
async def test_registrar_constancia_total_y_parcial() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        asignacion_id = await _crear_asignacion(client)

        res_total = await client.post(
            "/api/facturas/constancias-recibido",
            json={
                "asignacion_id": asignacion_id,
                "cantidad_entregada": "500 bultos de cemento",
                "monto_recibido_cop": 50_000_000,
                "fecha_entrega": "2026-12-11",
                "estado_bienes": "En buen estado",
                "municipio": "Quibdó",
                "entrega_parcial": False,
                "responsable_en_terreno": "Interventor de obra",
                "aprobado_por_responsable_en_terreno": True,
                "registrado_por": "Actor",
            },
        )
        assert res_total.status_code == 201, res_total.text
        assert res_total.json()["entrega_parcial"] is False

        res_parcial = await client.post(
            "/api/facturas/constancias-recibido",
            json={
                "asignacion_id": asignacion_id,
                "cantidad_entregada": "250 de 500 bultos de cemento",
                "monto_recibido_cop": 25_000_000,
                "fecha_entrega": "2026-12-09",
                "estado_bienes": "En buen estado",
                "municipio": "Quibdó",
                "entrega_parcial": True,
                "responsable_en_terreno": "Interventor de obra",
                "aprobado_por_responsable_en_terreno": True,
                "registrado_por": "Actor",
            },
        )
        assert res_parcial.status_code == 201
        assert res_parcial.json()["entrega_parcial"] is True


@pytest.mark.asyncio
async def test_constancia_sin_aprobacion_del_responsable_en_terreno_no_es_valida() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        asignacion_id = await _crear_asignacion(client)
        res = await client.post(
            "/api/facturas/constancias-recibido",
            json={
                "asignacion_id": asignacion_id,
                "cantidad_entregada": "500 bultos de cemento",
                "monto_recibido_cop": 50_000_000,
                "fecha_entrega": "2026-12-11",
                "estado_bienes": "En buen estado",
                "municipio": "Quibdó",
                "entrega_parcial": False,
                "responsable_en_terreno": "Interventor de obra",
                "aprobado_por_responsable_en_terreno": False,
                "registrado_por": "Actor",
            },
        )
        assert res.status_code == 422
        assert "aprobación del responsable en terreno" in res.json()["detail"]


@pytest.mark.asyncio
async def test_eventos_quedan_en_la_bitacora_unificada() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        asignacion_id = await _crear_asignacion(client)
        await client.post("/api/facturas", json=_factura_payload(asignacion_id))
        await client.post(
            "/api/facturas/constancias-recibido",
            json={
                "asignacion_id": asignacion_id,
                "cantidad_entregada": "500 bultos de cemento",
                "monto_recibido_cop": 50_000_000,
                "fecha_entrega": "2026-12-11",
                "estado_bienes": "En buen estado",
                "municipio": "Quibdó",
                "entrega_parcial": False,
                "responsable_en_terreno": "Interventor de obra",
                "aprobado_por_responsable_en_terreno": True,
                "registrado_por": "Actor",
            },
        )

        res = await client.get("/api/bitacora", params={"origen": "PLATAFORMA"})
        tipos = {entrada["tipo_evento"] for entrada in res.json()["entradas"]}
        assert {"FACTURA_CARGADA", "CONSTANCIA_RECIBIDO_REGISTRADA"} <= tipos


@pytest.mark.asyncio
async def test_factura_inexistente_devuelve_404() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        res = await client.get("/api/facturas/FAC-NO-EXISTE")
        assert res.status_code == 404
