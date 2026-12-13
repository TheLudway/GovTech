from __future__ import annotations

from datetime import date

import httpx
import pytest

from govtech_api.control_previo_schemas import CrearValidacionRequest, EvaluarTrayectoriaRequest, VerificarLegalRequest
from govtech_api.main import create_app
from tests.test_control_previo_trayectoria import _contexto, _crear_y_verificar_legal_limpia, _politica_req, _rues_activa
from tests.test_emergencia_procesos import FakeCromaGateway

EMERGENCIA_ID = "EMG-2026-CHOCO"


def _app(fake: FakeCromaGateway | None = None) -> httpx.ASGITransport:
    app = create_app(
        croma_gateway=fake
        or FakeCromaGateway(
            rues_by_nit={"900123456": _rues_activa()},
            # Trayectoria suficiente (>= minimo_contratos_acreditados=3 de _politica_req) para que
            # el camino "sin restricciones" quede VALIDADO y no VALIDADO CON TOPE REDUCIDO.
            secop_profiles={"900123456": {"found": True, "as_contractor": {"contracts": 5}}},
        ),
        # Misma fecha que test_control_previo_trayectoria.py: sus políticas de tope usan
        # vigente_desde="2026-12-12" por defecto, y una política solo es válida si
        # vigente_desde >= hoy.
        today=date(2026, 12, 12),
        actor_db_path=":memory:",
        rubro_db_path=":memory:",
        asignacion_db_path=":memory:",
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


async def _crear_rubro(client: httpx.AsyncClient, *, codigo: str, porcentaje_pb: int) -> None:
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


async def _preparar_validado(client: httpx.AsyncClient) -> str:
    """Proveedor VALIDADO sin restricciones (SECOP con suficientes contratos)."""
    res_pol = await client.post("/api/control-previo/politicas-tope", json=_politica_req().model_dump())
    assert res_pol.status_code == 201
    validacion_id = await _crear_y_verificar_legal_limpia(client)
    res_eval = await client.post(
        f"/api/control-previo/validaciones/{validacion_id}/evaluar-trayectoria",
        json=EvaluarTrayectoriaRequest().model_dump(),
    )
    assert res_eval.status_code == 200
    body = res_eval.json()
    assert body["estado_validacion"] == "VALIDADO", body
    return validacion_id


def _payload(*, actor_id: str, validacion_id: str, rubro_codigo: str = "RUB-AGUA", monto: int = 50_000_000_000) -> dict[str, object]:
    return {
        "emergencia_id": EMERGENCIA_ID,
        "actor_id": actor_id,
        "validacion_id": validacion_id,
        "rubro_codigo": rubro_codigo,
        "municipio": "Quibdó",
        "monto": monto,
        "proposito": "Suministro de agua potable",
        "responsable": "Actor",
    }


@pytest.mark.asyncio
async def test_camino_feliz_aprueba_y_descuenta_saldo_y_cupo() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client, monto=500_000_000_000)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)  # tope 125.000M
        validacion_id = await _preparar_validado(client)

        res = await client.post(
            "/api/asignaciones",
            json=_payload(actor_id=actor_id, validacion_id=validacion_id, monto=50_000_000_000),
        )
        assert res.status_code == 201, res.text
        asignacion = res.json()
        assert asignacion["estado"] == "APROBADA"
        assert asignacion["monto"] == 50_000_000_000
        assert asignacion["rubro_codigo"] == "RUB-AGUA"
        assert asignacion["municipio"] == "Quibdó"

        res_saldo = await client.get(f"/api/actores/{actor_id}/saldo")
        assert res_saldo.json()["saldo_disponible_cop"] == 450_000_000_000

        res_rubro = await client.get("/api/rubros/RUB-AGUA", params={"emergencia_id": EMERGENCIA_ID})
        assert res_rubro.json()["cupo_disponible_cop"] == 75_000_000_000


@pytest.mark.asyncio
async def test_bloquea_si_el_actor_no_tiene_saldo_disponible_suficiente() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client, monto=10_000_000_000)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)
        validacion_id = await _preparar_validado(client)

        res = await client.post(
            "/api/asignaciones",
            json=_payload(actor_id=actor_id, validacion_id=validacion_id, monto=50_000_000_000),
        )
        assert res.status_code == 422
        assert "Saldo Disponible" in res.json()["detail"]


@pytest.mark.asyncio
async def test_bloquea_si_el_proveedor_no_esta_validado() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)
        # Validación apenas iniciada: sin verificar-legal ni evaluar-trayectoria -> PENDIENTE DE REVISIÓN HUMANA.
        res_init = await client.post(
            "/api/control-previo/validaciones",
            json=CrearValidacionRequest(
                proveedor_id="PROV-01", proveedor_documento="NIT 900123456", contexto=_contexto()
            ).model_dump(),
        )
        validacion_id = res_init.json()["validacion_id"]

        res = await client.post(
            "/api/asignaciones",
            json=_payload(actor_id=actor_id, validacion_id=validacion_id, monto=10_000_000_000),
        )
        assert res.status_code == 422
        assert "Estado de Validación" in res.json()["detail"]


@pytest.mark.asyncio
async def test_bloquea_si_excede_el_cupo_disponible_del_rubro_y_sugiere_reasignacion() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client, monto=500_000_000_000)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=1000)  # tope 50.000M
        await _crear_rubro(client, codigo="RUB-SALUD", porcentaje_pb=2000)  # cupo 100.000M, candidato
        validacion_id = await _preparar_validado(client)

        res = await client.post(
            "/api/asignaciones",
            json=_payload(actor_id=actor_id, validacion_id=validacion_id, rubro_codigo="RUB-AGUA", monto=60_000_000_000),
        )
        assert res.status_code == 422
        detalle = res.json()["detail"]
        assert detalle["rubro_codigo"] == "RUB-AGUA"
        assert detalle["cupo_disponible_cop"] == 50_000_000_000
        sugerencias = {s["origen"] for s in detalle["sugerencias_reasignacion"]}
        assert "RUB-SALUD" in sugerencias or "RESERVA" in sugerencias


@pytest.mark.asyncio
async def test_bloquea_si_excede_el_tope_individual_del_proveedor() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client, monto=500_000_000_000)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)  # tope 125.000M, cupo de sobra

        await client.post(
            "/api/control-previo/politicas-tope",
            json=_politica_req(tope_inscripcion_tardia_cop=75_000_000).model_dump(),
        )
        validacion_id = await _crear_y_verificar_legal_limpia(client)
        res_eval = await client.post(
            f"/api/control-previo/validaciones/{validacion_id}/evaluar-trayectoria",
            json=EvaluarTrayectoriaRequest(inscripcion_tardia=True).model_dump(),
        )
        body = res_eval.json()
        assert body["estado_validacion"] == "VALIDADO CON TOPE REDUCIDO"
        assert body["margen_individual_disponible_cop"] == 75_000_000

        res = await client.post(
            "/api/asignaciones",
            json=_payload(actor_id=actor_id, validacion_id=validacion_id, monto=80_000_000),
        )
        assert res.status_code == 422
        assert "Tope Individual" in res.json()["detail"]


@pytest.mark.asyncio
async def test_cancelar_libera_saldo_y_cupo_y_conserva_el_registro() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client, monto=500_000_000_000)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)
        validacion_id = await _preparar_validado(client)

        res_crear = await client.post(
            "/api/asignaciones",
            json=_payload(actor_id=actor_id, validacion_id=validacion_id, monto=50_000_000_000),
        )
        asignacion_id = res_crear.json()["asignacion_id"]

        res_cancelar = await client.post(
            f"/api/asignaciones/{asignacion_id}/cancelar",
            json={"motivo": "El proveedor no pudo cumplir el cronograma", "responsable": "Coordinador"},
        )
        assert res_cancelar.status_code == 200
        cancelada = res_cancelar.json()
        assert cancelada["estado"] == "CANCELADA"
        assert cancelada["motivo_cancelacion"] == "El proveedor no pudo cumplir el cronograma"
        # El registro original se conserva (monto, proveedor, rubro) junto con el de la cancelación.
        assert cancelada["monto"] == 50_000_000_000
        assert cancelada["rubro_codigo"] == "RUB-AGUA"

        res_saldo = await client.get(f"/api/actores/{actor_id}/saldo")
        assert res_saldo.json()["saldo_disponible_cop"] == 500_000_000_000
        res_rubro = await client.get("/api/rubros/RUB-AGUA", params={"emergencia_id": EMERGENCIA_ID})
        assert res_rubro.json()["cupo_disponible_cop"] == 125_000_000_000

        res_doble = await client.post(
            f"/api/asignaciones/{asignacion_id}/cancelar",
            json={"motivo": "Intento de cancelar dos veces", "responsable": "Coordinador"},
        )
        assert res_doble.status_code == 422


@pytest.mark.asyncio
async def test_eventos_de_asignaciones_quedan_en_la_bitacora_unificada() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)
        validacion_id = await _preparar_validado(client)

        res_crear = await client.post(
            "/api/asignaciones",
            json=_payload(actor_id=actor_id, validacion_id=validacion_id, monto=10_000_000_000),
        )
        asignacion_id = res_crear.json()["asignacion_id"]
        await client.post(
            f"/api/asignaciones/{asignacion_id}/cancelar",
            json={"motivo": "Se verifica que queda en la bitácora", "responsable": "Coordinador"},
        )

        res = await client.get("/api/bitacora", params={"origen": "PLATAFORMA"})
        tipos = {entrada["tipo_evento"] for entrada in res.json()["entradas"]}
        assert {"ASIGNACION_APROBADA", "ASIGNACION_CANCELADA"} <= tipos


@pytest.mark.asyncio
async def test_asignacion_inexistente_devuelve_404() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        res = await client.get("/api/asignaciones/ASG-NO-EXISTE")
        assert res.status_code == 404
