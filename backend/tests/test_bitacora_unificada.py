from __future__ import annotations

from datetime import UTC, date, datetime

import httpx
import pytest

from govtech_api.bitacora import GENESIS_HASH, BitacoraAuditable, _calcular_hash
from govtech_api.control_previo_schemas import CrearValidacionRequest
from govtech_api.main import create_app
from tests.test_control_previo_legal import _contexto
from tests.test_emergencia_procesos import FakeCromaGateway

AHORA = datetime(2026, 12, 13, 10, 30, tzinfo=UTC)


def _app(bitacora: BitacoraAuditable | None = None) -> httpx.AsyncClient:
    app = create_app(
        croma_gateway=FakeCromaGateway(),
        today=date(2026, 12, 12),
        bitacora=bitacora,
        ahora=lambda: AHORA,
    )
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def _iniciar_validacion(client: httpx.AsyncClient, proveedor: str = "900101101") -> str:
    res = await client.post(
        "/api/control-previo/validaciones",
        json=CrearValidacionRequest(
            proveedor_id=f"PROV-{proveedor}",
            proveedor_documento=proveedor,
            contexto=_contexto(),
        ).model_dump(),
    )
    assert res.status_code == 201
    validacion_id: str = res.json()["validacion_id"]
    return validacion_id


def _evento(**extra: object) -> dict[str, object]:
    evento: dict[str, object] = {
        "tipo_evento": "RUBRO_MODIFICADO",
        "responsable": "Ana Gómez <ana@ungrd.gov.co> · Coordinador",
        "resumen": "Modificó RUB-AGUA: 25 % → 30 %",
        "motivo": "Ajuste aprobado en comité de emergencia",
        "emergencia_id": "EMG-2026-001",
        "datos": {"codigo": "RUB-AGUA", "antesPb": 2500, "despuesPb": 3000},
    }
    evento.update(extra)
    return evento


@pytest.mark.asyncio
async def test_expone_los_eventos_reales_de_control_previo_con_su_cadena() -> None:
    async with _app() as client:
        val_id = await _iniciar_validacion(client)

        res = await client.get("/api/bitacora")
        assert res.status_code == 200
        pagina = res.json()

        assert pagina["total"] == 1
        assert pagina["integridad"] == {
            "integra": True,
            "total_entradas": 1,
            "seq_alterada": None,
            "ultimo_hash": pagina["entradas"][0]["hash"],
        }
        entrada = pagina["entradas"][0]
        assert entrada["seq"] == 1
        assert entrada["prev_hash"] == GENESIS_HASH
        assert entrada["origen"] == "CONTROL_PREVIO"
        assert entrada["tipo_evento"] == "INICIO_VALIDACION_REGIMEN"
        assert entrada["validacion_id"] == val_id

        # Es la misma Bitácora que expone Control Previo: no hay dos fuentes.
        legado = (await client.get("/api/control-previo/bitacora")).json()
        assert [e["hash"] for e in legado] == [entrada["hash"]]


@pytest.mark.asyncio
async def test_anexar_un_evento_de_plataforma_lo_encadena_en_la_misma_bitacora() -> None:
    async with _app() as client:
        await _iniciar_validacion(client)
        cp = (await client.get("/api/bitacora")).json()["entradas"][0]

        res = await client.post("/api/bitacora/eventos", json=_evento())
        assert res.status_code == 201
        nueva = res.json()

        assert nueva["seq"] == 2
        assert nueva["prev_hash"] == cp["hash"]
        assert nueva["origen"] == "PLATAFORMA"
        # La fecha la pone el servidor, no el cliente.
        assert nueva["fecha"] == "2026-12-13T10:30:00+00:00"
        assert nueva["emergencia_id"] == "EMG-2026-001"
        assert nueva["motivo"] == "Ajuste aprobado en comité de emergencia"
        assert nueva["datos"] == {"codigo": "RUB-AGUA", "antesPb": 2500, "despuesPb": 3000}
        assert nueva["validacion_id"] == ""

        integridad = (await client.get("/api/bitacora/integridad")).json()
        assert integridad["integra"] is True
        assert integridad["total_entradas"] == 2
        assert integridad["ultimo_hash"] == nueva["hash"]


@pytest.mark.asyncio
async def test_filtra_por_tipo_origen_emergencia_y_fecha_y_pagina() -> None:
    async with _app() as client:
        await _iniciar_validacion(client, "900101101")  # 2026-12-12, CONTROL_PREVIO
        await _iniciar_validacion(client, "900202202")
        for i in range(3):
            res = await client.post(
                "/api/bitacora/eventos",
                json=_evento(tipo_evento="COMPROMISO_VERIFICADO", resumen=f"Verificó COMP-00{i + 1}"),
            )
            assert res.status_code == 201
        res = await client.post("/api/bitacora/eventos", json=_evento(emergencia_id="secop_ii:CO1.REQ.1"))
        assert res.status_code == 201

        async def consultar(params: dict[str, str | int | list[str]]) -> dict[str, object]:
            r = await client.get("/api/bitacora", params=params)
            assert r.status_code == 200
            body: dict[str, object] = r.json()
            return body

        def seqs(pagina: dict[str, object]) -> list[int]:
            entradas = pagina["entradas"]
            assert isinstance(entradas, list)
            return [e["seq"] for e in entradas]

        todas = await consultar({})
        assert todas["total"] == 6
        assert seqs(todas) == [6, 5, 4, 3, 2, 1]  # más recientes primero por defecto

        assert seqs(await consultar({"orden": "asc", "limit": 2})) == [1, 2]
        pag2 = await consultar({"orden": "asc", "limit": 2, "offset": 2})
        assert (pag2["total"], seqs(pag2)) == (6, [3, 4])

        assert seqs(await consultar({"tipo_evento": "COMPROMISO_VERIFICADO"})) == [5, 4, 3]
        assert seqs(await consultar({"tipo_evento": ["COMPROMISO_VERIFICADO", "RUBRO_MODIFICADO"]})) == [6, 5, 4, 3]
        assert seqs(await consultar({"origen": "CONTROL_PREVIO"})) == [2, 1]
        assert seqs(await consultar({"emergencia_id": "secop_ii:CO1.REQ.1"})) == [6]
        assert seqs(await consultar({"hasta": "2026-12-12"})) == [2, 1]
        assert seqs(await consultar({"desde": "2026-12-13", "hasta": "2026-12-13"})) == [6, 5, 4, 3]

        # La integridad siempre es de la cadena completa, aunque la página esté filtrada.
        filtrada = await consultar({"tipo_evento": "NO_EXISTE"})
        assert filtrada["total"] == 0
        assert filtrada["integridad"] == {**todas["integridad"]}  # type: ignore[dict-item]


@pytest.mark.asyncio
async def test_rechaza_parametros_y_eventos_invalidos() -> None:
    async with _app() as client:
        assert (await client.get("/api/bitacora", params={"desde": "2026-12-14", "hasta": "2026-12-13"})).status_code == 422
        assert (await client.get("/api/bitacora", params={"limit": 501})).status_code == 422
        assert (await client.get("/api/bitacora", params={"origen": "OTRO"})).status_code == 422

        # Nadie puede falsificar un evento reservado de Control Previo.
        res = await client.post("/api/bitacora/eventos", json=_evento(tipo_evento="VERIFICACION_IDENTIDAD_Y_LEGAL"))
        assert res.status_code == 422
        assert "reservado de Control Previo" in res.text

        assert (await client.post("/api/bitacora/eventos", json=_evento(tipo_evento="minusculas"))).status_code == 422
        assert (await client.post("/api/bitacora/eventos", json=_evento(responsable="  "))).status_code == 422
        grande = {"x": "a" * 50_001}
        assert (await client.post("/api/bitacora/eventos", json=_evento(datos=grande))).status_code == 422

        # Nada de lo rechazado quedó anexado.
        assert (await client.get("/api/bitacora")).json()["total"] == 0


@pytest.mark.asyncio
async def test_una_alteracion_retroactiva_se_detecta_desde_el_endpoint() -> None:
    bitacora = BitacoraAuditable()
    async with _app(bitacora) as client:
        await _iniciar_validacion(client)
        for i in range(3):
            res = await client.post("/api/bitacora/eventos", json=_evento(resumen=f"Cambio {i + 1}"))
            assert res.status_code == 201
        assert (await client.get("/api/bitacora/integridad")).json()["integra"] is True

        # 1) Se edita el contenido de la entrada 2 sin recalcular su huella.
        original = bitacora._entradas[1]
        bitacora._entradas[1] = original.model_copy(update={"resumen": "Modificó RUB-AGUA: 25 % → 90 %"})
        integridad = (await client.get("/api/bitacora")).json()["integridad"]
        assert integridad == {**integridad, "integra": False, "seq_alterada": 2}

        # 2) El atacante recalcula la huella de la entrada editada: su contenido "cuadra",
        #    pero la entrada siguiente apunta al hash anterior y la cadena se rompe en la 3.
        falsa = original.model_copy(update={"datos": {"codigo": "RUB-AGUA", "antesPb": 2500, "despuesPb": 9000}})
        hash_falso = _calcular_hash(
            seq=falsa.seq,
            fecha=falsa.fecha,
            tipo_evento=falsa.tipo_evento,
            responsable=falsa.responsable,
            validacion_id=falsa.validacion_id,
            resumen=falsa.resumen,
            evidencia_ref=falsa.evidencia_ref,
            prev_hash=falsa.prev_hash,
            origen=falsa.origen,
            emergencia_id=falsa.emergencia_id,
            motivo=falsa.motivo,
            datos=falsa.datos,
        )
        bitacora._entradas[1] = falsa.model_copy(update={"hash": hash_falso})
        integridad = (await client.get("/api/bitacora/integridad")).json()
        assert (integridad["integra"], integridad["seq_alterada"]) == (False, 3)

        # 3) Borrar una entrada también se detecta: la siguiente queda con un seq que no corresponde.
        bitacora._entradas[1] = original
        assert (await client.get("/api/bitacora/integridad")).json()["integra"] is True
        del bitacora._entradas[2]
        integridad = (await client.get("/api/bitacora/integridad")).json()
        assert (integridad["integra"], integridad["seq_alterada"]) == (False, 4)
