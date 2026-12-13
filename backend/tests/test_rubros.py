from __future__ import annotations

from datetime import date

import httpx
import pytest

from govtech_api.main import create_app
from tests.test_emergencia_procesos import FakeCromaGateway


def _app() -> httpx.ASGITransport:
    app = create_app(
        croma_gateway=FakeCromaGateway(),
        today=date(2026, 12, 13),
        actor_db_path=":memory:",
        rubro_db_path=":memory:",
    )
    return httpx.ASGITransport(app=app)


async def _registrar_actor_con_bolsa(
    client: httpx.AsyncClient,
    *,
    emergencia_id: str = "EMG-2026-CHOCO",
    monto: int = 500_000_000_000,
) -> str:
    """Registra un Actor y un Compromiso Presupuestal verificado: deja la Bolsa Total en `monto`."""
    res_actor = await client.post(
        "/api/actores",
        json={
            "emergencia_id": emergencia_id,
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


@pytest.mark.asyncio
async def test_crear_rubro_calcula_tope_contra_la_bolsa_total_real() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        await _registrar_actor_con_bolsa(client, monto=500_000_000_000)

        payload = {
            "emergencia_id": "EMG-2026-CHOCO",
            "codigo": "RUB-AGUA",
            "nombre": "Agua y Saneamiento",
            "porcentaje_pb": 2500,  # 25 %
            "responsable": "Coordinador",
        }
        res = await client.post("/api/rubros", json=payload)
        assert res.status_code == 201
        rubro = res.json()

        assert rubro["codigo"] == "RUB-AGUA"
        assert rubro["porcentaje_pb"] == 2500
        assert rubro["bolsa_total_cop"] == 500_000_000_000
        assert rubro["tope_cop"] == 125_000_000_000
        assert rubro["cupo_disponible_cop"] == 125_000_000_000
        assert rubro["estado"] == "DENTRO_DEL_TOPE"


async def _crear_rubro(
    client: httpx.AsyncClient,
    *,
    codigo: str,
    porcentaje_pb: int,
    asignado: int = 0,
    emergencia_id: str = "EMG-2026-CHOCO",
) -> dict[str, object]:
    res = await client.post(
        "/api/rubros",
        json={
            "emergencia_id": emergencia_id,
            "codigo": codigo,
            "nombre": codigo,
            "porcentaje_pb": porcentaje_pb,
            "asignado": asignado,
            "responsable": "Coordinador",
        },
    )
    assert res.status_code == 201, res.text
    result: dict[str, object] = res.json()
    return result


@pytest.mark.asyncio
async def test_crear_rubro_que_supera_el_100_por_ciento_se_bloquea() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=7000)

        res = await client.post(
            "/api/rubros",
            json={
                "emergencia_id": "EMG-2026-CHOCO",
                "codigo": "RUB-SALUD",
                "nombre": "Salud",
                "porcentaje_pb": 3500,
                "responsable": "Coordinador",
            },
        )
        assert res.status_code == 422
        assert "100" in res.json()["detail"]


@pytest.mark.asyncio
async def test_crear_rubro_duplicado_en_la_misma_emergencia_se_bloquea() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)

        res = await client.post(
            "/api/rubros",
            json={
                "emergencia_id": "EMG-2026-CHOCO",
                "codigo": "RUB-AGUA",
                "nombre": "Agua (otra vez)",
                "porcentaje_pb": 1000,
                "responsable": "Coordinador",
            },
        )
        assert res.status_code == 422
        assert "ya está asociado" in res.json()["detail"]


@pytest.mark.asyncio
async def test_crear_rubro_con_asignado_mayor_al_tope_se_bloquea() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        await _registrar_actor_con_bolsa(client, monto=100_000_000_000)

        res = await client.post(
            "/api/rubros",
            json={
                "emergencia_id": "EMG-2026-CHOCO",
                "codigo": "RUB-AGUA",
                "nombre": "Agua",
                "porcentaje_pb": 1000,  # tope = 10.000.000.000
                "asignado": 20_000_000_000,
                "responsable": "Coordinador",
            },
        )
        assert res.status_code == 422
        assert "supera el tope" in res.json()["detail"]


@pytest.mark.asyncio
async def test_reasignar_mueve_puntos_entre_rubros_y_recalcula_cupo() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        await _registrar_actor_con_bolsa(client, monto=500_000_000_000)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)
        await _crear_rubro(client, codigo="RUB-SALUD", porcentaje_pb=1000)

        res = await client.post(
            "/api/rubros/reasignar",
            params={"emergencia_id": "EMG-2026-CHOCO"},
            json={
                "origen": "RUB-AGUA",
                "destino": "RUB-SALUD",
                "puntos_pb": 500,
                "motivo": "Más necesidad en salud que en agua esta semana",
                "responsable": "Coordinador",
            },
        )
        assert res.status_code == 200
        actualizados = {r["codigo"]: r for r in res.json()}
        assert actualizados["RUB-AGUA"]["porcentaje_pb"] == 2000
        assert actualizados["RUB-SALUD"]["porcentaje_pb"] == 1500
        assert actualizados["RUB-AGUA"]["tope_cop"] == 100_000_000_000
        assert actualizados["RUB-SALUD"]["tope_cop"] == 75_000_000_000


@pytest.mark.asyncio
async def test_reasignar_desde_reserva_hacia_un_rubro() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        await _registrar_actor_con_bolsa(client, monto=500_000_000_000)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)

        res = await client.post(
            "/api/rubros/reasignar",
            params={"emergencia_id": "EMG-2026-CHOCO"},
            json={
                "origen": "RESERVA",
                "destino": "RUB-AGUA",
                "puntos_pb": 1000,
                "motivo": "Usar parte de la reserva sin distribuir en Agua",
                "responsable": "Coordinador",
            },
        )
        assert res.status_code == 200
        assert res.json()[0]["porcentaje_pb"] == 3500


@pytest.mark.asyncio
async def test_reasignar_que_excede_lo_disponible_en_el_origen_se_bloquea() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=1000)
        await _crear_rubro(client, codigo="RUB-SALUD", porcentaje_pb=1000)

        res = await client.post(
            "/api/rubros/reasignar",
            params={"emergencia_id": "EMG-2026-CHOCO"},
            json={
                "origen": "RUB-AGUA",
                "destino": "RUB-SALUD",
                "puntos_pb": 2000,
                "motivo": "Mover más de lo que tiene disponible el origen",
                "responsable": "Coordinador",
            },
        )
        assert res.status_code == 422
        assert "disponible" in res.json()["detail"]


@pytest.mark.asyncio
async def test_reasignar_que_dejaria_un_rubro_dentro_del_tope_en_sobre_tope_se_bloquea() -> None:
    # Igual que `validarReasignacion` en rubros.domain.ts: una reasignación que el propio
    # Coordinador dispara no puede empujar un Rubro a SOBRE_TOPE por sí misma. Esa transición solo
    # ocurre como efecto de una reducción de la Bolsa Total (ver test_calcular_rubro.py), nunca como
    # una acción directa sin reducir antes lo asignado.
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        await _registrar_actor_con_bolsa(client, monto=500_000_000_000)
        # tope 25 % de 500.000M = 125.000M; asignado 100.000M, dentro del tope.
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500, asignado=100_000_000_000)
        await _crear_rubro(client, codigo="RUB-SALUD", porcentaje_pb=1000)

        # Mover 15 puntos de Agua a Salud bajaría su tope a 50.000M, por debajo de lo asignado
        # (100.000M): se bloquea en vez de dejarlo SOBRE_TOPE por una acción directa.
        res = await client.post(
            "/api/rubros/reasignar",
            params={"emergencia_id": "EMG-2026-CHOCO"},
            json={
                "origen": "RUB-AGUA",
                "destino": "RUB-SALUD",
                "puntos_pb": 1500,
                "motivo": "Intentar reducir Agua por debajo de lo ya asignado",
                "responsable": "Coordinador",
            },
        )
        assert res.status_code == 422
        assert "por debajo de lo" in res.json()["detail"]

        # Nada cambió: Agua sigue DENTRO_DEL_TOPE con su porcentaje original.
        res_get = await client.get("/api/rubros/RUB-AGUA", params={"emergencia_id": "EMG-2026-CHOCO"})
        assert res_get.json()["estado"] == "DENTRO_DEL_TOPE"
        assert res_get.json()["porcentaje_pb"] == 2500


@pytest.mark.asyncio
async def test_eventos_de_rubros_quedan_en_la_bitacora_unificada() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        await _registrar_actor_con_bolsa(client)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)
        await _crear_rubro(client, codigo="RUB-SALUD", porcentaje_pb=1000)
        await client.post(
            "/api/rubros/reasignar",
            params={"emergencia_id": "EMG-2026-CHOCO"},
            json={
                "origen": "RUB-AGUA",
                "destino": "RUB-SALUD",
                "puntos_pb": 500,
                "motivo": "Confirmar que el evento queda en la bitácora",
                "responsable": "Coordinador",
            },
        )

        res = await client.get("/api/bitacora", params={"origen": "PLATAFORMA"})
        tipos = {entrada["tipo_evento"] for entrada in res.json()["entradas"]}
        assert {"RUBRO_CREADO", "RUBRO_REASIGNADO"} <= tipos


@pytest.mark.asyncio
async def test_resumen_de_rubros_refleja_bolsa_total_y_reserva() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        await _registrar_actor_con_bolsa(client, monto=500_000_000_000)
        await _crear_rubro(client, codigo="RUB-AGUA", porcentaje_pb=2500)
        await _crear_rubro(client, codigo="RUB-SALUD", porcentaje_pb=1000)

        res = await client.get("/api/rubros/resumen", params={"emergencia_id": "EMG-2026-CHOCO"})
        assert res.status_code == 200
        resumen = res.json()
        assert resumen["bolsa_total_cop"] == 500_000_000_000
        assert resumen["distribuido_pb"] == 3500
        assert resumen["reserva_pb"] == 6500
        assert resumen["reserva_cop"] == 325_000_000_000
