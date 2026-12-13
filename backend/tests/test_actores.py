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
    )
    return httpx.ASGITransport(app=app)


@pytest.mark.asyncio
async def test_registrar_actor_y_consultarlo_devuelve_su_perfil_institucional() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        payload = {
            "emergencia_id": "EMG-2026-CHOCO",
            "nombre": "Alcaldía de Quibdó",
            "tipo": "PUBLICO",
            "identificador": "891680000-1",
            "perfil_institucional": "Entidad territorial ejecutora de recursos de la Emergencia.",
            "responsable": "Secretaría de Hacienda",
        }

        res = await client.post("/api/actores", json=payload)
        assert res.status_code == 201
        actor = res.json()

        assert actor["nombre"] == "Alcaldía de Quibdó"
        assert actor["tipo"] == "PUBLICO"
        assert actor["emergencia_id"] == "EMG-2026-CHOCO"
        assert actor["identificador"] == "891680000-1"
        assert actor["registrado_por"] == "Secretaría de Hacienda"
        assert actor["fecha_registro"] == "2026-12-13"
        actor_id = actor["actor_id"]
        assert actor_id.startswith("ACT-")

        res_get = await client.get(f"/api/actores/{actor_id}")
        assert res_get.status_code == 200
        assert res_get.json() == actor


async def _registrar_actor(client: httpx.AsyncClient, **overrides: str) -> str:
    payload = {
        "emergencia_id": "EMG-2026-CHOCO",
        "nombre": "Alcaldía de Quibdó",
        "tipo": "PUBLICO",
        "identificador": "891680000-1",
        "perfil_institucional": "Entidad territorial ejecutora de recursos de la Emergencia.",
        "responsable": "Secretaría de Hacienda",
        **overrides,
    }
    res = await client.post("/api/actores", json=payload)
    assert res.status_code == 201
    return str(res.json()["actor_id"])


@pytest.mark.asyncio
async def test_cargar_compromiso_en_cop_queda_pendiente_de_aprobacion() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor(client)

        payload = {
            "monto": 500_000_000,
            "moneda": "COP",
            "documento_soporte": {"tipo": "CDP", "referencia": "CDP-2026-0042"},
            "cargado_por": "Tesorero Municipal",
        }
        res = await client.post(f"/api/actores/{actor_id}/compromisos", json=payload)
        assert res.status_code == 201
        compromiso = res.json()

        assert compromiso["actor_id"] == actor_id
        assert compromiso["emergencia_id"] == "EMG-2026-CHOCO"
        assert compromiso["monto_original"] == 500_000_000
        assert compromiso["moneda_original"] == "COP"
        assert compromiso["equivalente_cop"] == 500_000_000
        assert compromiso["estado"] == "PENDIENTE_APROBACION"
        assert compromiso["tasa_cambio"] is None


@pytest.mark.asyncio
async def test_cargar_compromiso_en_moneda_extranjera_sin_tasa_queda_pendiente_de_tasa() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor(client)

        payload = {
            "monto": 100_000,
            "moneda": "USD",
            "documento_soporte": {"tipo": "ACTA_CONVENIO_DONACION", "referencia": "ACTA-COOP-009"},
            "cargado_por": "Oficial de Cooperación",
        }
        res = await client.post(f"/api/actores/{actor_id}/compromisos", json=payload)
        assert res.status_code == 201
        compromiso = res.json()

        assert compromiso["moneda_original"] == "USD"
        assert compromiso["equivalente_cop"] is None
        assert compromiso["estado"] == "PENDIENTE_TASA"
        assert compromiso["tasa_cambio"] is None


async def _cargar_compromiso_cop(
    client: httpx.AsyncClient, actor_id: str, *, cargado_por: str = "Tesorero Municipal"
) -> dict[str, object]:
    payload = {
        "monto": 500_000_000,
        "moneda": "COP",
        "documento_soporte": {"tipo": "CDP", "referencia": "CDP-2026-0042"},
        "cargado_por": cargado_por,
    }
    res = await client.post(f"/api/actores/{actor_id}/compromisos", json=payload)
    assert res.status_code == 201
    result: dict[str, object] = res.json()
    return result


@pytest.mark.asyncio
async def test_aprobar_compromiso_con_mismo_usuario_que_lo_cargo_se_bloquea() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor(client)
        compromiso = await _cargar_compromiso_cop(client, actor_id, cargado_por="Tesorero Municipal")

        res = await client.post(
            f"/api/actores/compromisos/{compromiso['compromiso_id']}/aprobar",
            json={"aprobado_por": "Tesorero Municipal"},
        )
        assert res.status_code == 422
        assert "distinto de quien" in res.json()["detail"]


@pytest.mark.asyncio
async def test_aprobar_compromiso_con_usuario_distinto_lo_verifica_e_incrementa_saldo() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor(client)
        compromiso = await _cargar_compromiso_cop(client, actor_id, cargado_por="Tesorero Municipal")

        res = await client.post(
            f"/api/actores/compromisos/{compromiso['compromiso_id']}/aprobar",
            json={"aprobado_por": "Secretaria de Hacienda"},
        )
        assert res.status_code == 200
        aprobado = res.json()
        assert aprobado["estado"] == "VERIFICADO"
        assert aprobado["aprobado_por"] == "Secretaria de Hacienda"

        res_saldo = await client.get(f"/api/actores/{actor_id}/saldo")
        assert res_saldo.status_code == 200
        saldo = res_saldo.json()
        assert saldo["compromisos_verificados_cop"] == 500_000_000
        assert saldo["saldo_disponible_cop"] == 500_000_000

        res_bolsa = await client.get(
            "/api/actores/bolsa-total", params={"emergencia_id": "EMG-2026-CHOCO"}
        )
        assert res_bolsa.status_code == 200
        assert res_bolsa.json()["bolsa_total_cop"] == 500_000_000


@pytest.mark.asyncio
async def test_aprobar_compromiso_pendiente_de_tasa_se_bloquea() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor(client)
        payload = {
            "monto": 100_000,
            "moneda": "USD",
            "documento_soporte": {"tipo": "ACTA_CONVENIO_DONACION", "referencia": "ACTA-COOP-009"},
            "cargado_por": "Oficial de Cooperación",
        }
        res_carga = await client.post(f"/api/actores/{actor_id}/compromisos", json=payload)
        compromiso_id = res_carga.json()["compromiso_id"]

        res = await client.post(
            f"/api/actores/compromisos/{compromiso_id}/aprobar",
            json={"aprobado_por": "Secretaria de Hacienda"},
        )
        assert res.status_code == 422
        assert "tasa de cambio" in res.json()["detail"]


@pytest.mark.asyncio
async def test_registrar_tasa_cambio_resuelve_pendiente_y_permite_aprobar() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor(client)
        payload = {
            "monto": 100_000,
            "moneda": "USD",
            "documento_soporte": {"tipo": "ACTA_CONVENIO_DONACION", "referencia": "ACTA-COOP-009"},
            "cargado_por": "Oficial de Cooperación",
        }
        res_carga = await client.post(f"/api/actores/{actor_id}/compromisos", json=payload)
        compromiso_id = res_carga.json()["compromiso_id"]

        res_tasa = await client.post(
            f"/api/actores/compromisos/{compromiso_id}/registrar-tasa",
            json={
                "tasa_cambio": 4000.0,
                "fuente_tasa": "TRM oficial Banco de la República",
                "fecha_tasa": "2026-12-13",
                "responsable": "Coordinador",
            },
        )
        assert res_tasa.status_code == 200
        actualizado = res_tasa.json()
        assert actualizado["estado"] == "PENDIENTE_APROBACION"
        assert actualizado["equivalente_cop"] == 400_000_000

        res_aprobar = await client.post(
            f"/api/actores/compromisos/{compromiso_id}/aprobar",
            json={"aprobado_por": "Secretaria de Hacienda"},
        )
        assert res_aprobar.status_code == 200
        assert res_aprobar.json()["estado"] == "VERIFICADO"


@pytest.mark.asyncio
async def test_rechazar_compromiso_queda_en_estado_final_con_motivo() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor(client)
        compromiso = await _cargar_compromiso_cop(client, actor_id)

        res = await client.post(
            f"/api/actores/compromisos/{compromiso['compromiso_id']}/rechazar",
            json={"responsable": "Coordinador", "motivo": "Documento soporte ilegible"},
        )
        assert res.status_code == 200
        rechazado = res.json()
        assert rechazado["estado"] == "RECHAZADO"
        assert rechazado["motivo_rechazo"] == "Documento soporte ilegible"


@pytest.mark.asyncio
async def test_eventos_de_actores_quedan_en_la_bitacora_unificada() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor(client)
        compromiso = await _cargar_compromiso_cop(client, actor_id)
        await client.post(
            f"/api/actores/compromisos/{compromiso['compromiso_id']}/aprobar",
            json={"aprobado_por": "Secretaria de Hacienda"},
        )

        res = await client.get("/api/bitacora", params={"origen": "PLATAFORMA"})
        assert res.status_code == 200
        tipos = {entrada["tipo_evento"] for entrada in res.json()["entradas"]}
        assert {"ACTOR_REGISTRADO", "COMPROMISO_CARGADO", "COMPROMISO_APROBADO"} <= tipos


@pytest.mark.asyncio
async def test_cargar_compromiso_para_actor_inexistente_devuelve_404() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        payload = {
            "monto": 1_000_000,
            "moneda": "COP",
            "documento_soporte": {"tipo": "CDP", "referencia": "CDP-X"},
            "cargado_por": "Tesorero",
        }
        res = await client.post("/api/actores/ACT-NO-EXISTE/compromisos", json=payload)
        assert res.status_code == 404


@pytest.mark.asyncio
async def test_rechazar_compromiso_ya_verificado_se_bloquea() -> None:
    async with httpx.AsyncClient(transport=_app(), base_url="http://test") as client:
        actor_id = await _registrar_actor(client)
        compromiso = await _cargar_compromiso_cop(client, actor_id)
        await client.post(
            f"/api/actores/compromisos/{compromiso['compromiso_id']}/aprobar",
            json={"aprobado_por": "Secretaria de Hacienda"},
        )

        res = await client.post(
            f"/api/actores/compromisos/{compromiso['compromiso_id']}/rechazar",
            json={"responsable": "Coordinador", "motivo": "Intento tardío"},
        )
        assert res.status_code == 422
        assert "estado final" in res.json()["detail"]
