from datetime import date
from typing import Any

import httpx
import pytest


class FakeCromaGateway:
    def __init__(
        self,
        processes_by_query: dict[str, list[dict[str, Any]]] | None = None,
        process_records: dict[str, dict[str, Any]] | None = None,
        bidders_by_process: dict[str, list[dict[str, Any]]] | None = None,
        rues_by_nit: dict[str, dict[str, Any] | Exception] | None = None,
        secop_profiles: dict[str, dict[str, Any] | Exception] | None = None,
        secop_sanctions: dict[str, list[dict[str, Any]] | Exception] | None = None,
        pep_by_doc: dict[str, dict[str, Any] | Exception] | None = None,
    ) -> None:
        self.processes_by_query = processes_by_query or {}
        self.process_records = process_records or {}
        self.bidders_by_process = bidders_by_process or {}
        self.rues_by_nit = rues_by_nit or {}
        self.secop_profiles = secop_profiles or {}
        self.secop_sanctions = secop_sanctions or {}
        self.pep_by_doc = pep_by_doc or {}

    async def search_processes(
        self,
        *,
        query: str = "",
        from_date: str = "2026-08-10",
        department: str = "",
        status: str = "",
        modality: str = "",
        platform: str = "any",
        per_page: int = 50,
    ) -> dict[str, Any]:
        rows = self.processes_by_query.get(query, [])
        return {
            "as_of": "2026-12-12T22:00:00Z",
            "total": len(rows),
            "results": rows,
        }

    async def get_process_record(self, record_id: str) -> dict[str, Any]:
        proc = self.process_records.get(record_id)
        return {
            "as_of": "2026-12-12T22:00:00Z",
            "found": proc is not None,
            "record_id": record_id,
            "process": proc,
        }

    async def search_bidders(self, process_id: str, per_page: int = 100) -> dict[str, Any]:
        rows = self.bidders_by_process.get(process_id, [])
        return {
            "as_of": "2026-12-12T22:00:00Z",
            "total": len(rows),
            "results": rows,
        }

    async def get_rues_entity_by_nit(self, nit: str) -> dict[str, Any]:
        val = self.rues_by_nit.get(nit, {"found": False, "entity": None})
        if isinstance(val, Exception):
            raise val
        return val

    async def get_secop_profile(self, document: str) -> dict[str, Any]:
        val = self.secop_profiles.get(document, {"found": False, "as_contractor": {"contracts": 0}})
        if isinstance(val, Exception):
            raise val
        return val

    async def search_secop_sanctions(self, provider_document: str) -> dict[str, Any]:
        val = self.secop_sanctions.get(provider_document, [])
        if isinstance(val, Exception):
            raise val
        return {"total": len(val), "results": val}

    async def get_pep_person(self, document_number: str) -> dict[str, Any]:
        val = self.pep_by_doc.get(
            document_number,
            {"found": False, "exposed_now": False, "related_to_exposed_now": False},
        )
        if isinstance(val, Exception):
            raise val
        return val


def _proc(
    proc_id: str,
    *,
    entity: str = "ALCALDÍA DE SAN JOSÉ DEL PALMAR//",
    entity_nit: str = "891680080",
    department: str = "Chocó",
    city: str = "San José del Palmar",
    name: str = "REHABILITACIÓN DE RED DE ACUEDUCTO AFECTADA POR EL SISMO DEL 10 DE AGOSTO",
    description: str = "SUMINISTRO E INSTALACIÓN DE TUBERÍA Y PLANTA POTABILIZADORA",
    modality: str = "Contratación directa",
    modality_justification: str | None = "Urgencia manifiesta",
    modality_cause: str | None = None,
    unspsc_code: str = "V1.47101500",
    base_price: int = 250_000_000,
    status: str = "Evaluación",
    opening_status: str = "Abierto",
    published_date: str = "2026-09-15",
    bid_deadline: str | None = "2026-09-20",
    unique_responding_providers: int = 3,
    notice_uid: str | None = "CO1.NTC.999001",
) -> dict[str, Any]:
    return {
        "id": proc_id,
        "platform": "secop_ii",
        "process_id": proc_id.split(":", 1)[-1],
        "reference": f"REF-{proc_id}",
        "notice_uid": notice_uid,
        "portfolio_id": "CO1.BDOS.100",
        "entity": entity,
        "entity_nit": entity_nit,
        "entity_department": department,
        "entity_city": city,
        "name": name,
        "description": description,
        "unspsc_code": unspsc_code,
        "modality": modality,
        "modality_justification": modality_justification,
        "modality_cause": modality_cause,
        "contract_type": "Obra",
        "base_price": base_price,
        "status": status,
        "opening_status": opening_status,
        "awarded": False,
        "published_date": published_date,
        "bid_deadline": bid_deadline,
        "unique_responding_providers": unique_responding_providers,
        "url": f"https://community.secop.gov.co/Public/Tendering/OpportunityDetail/Index?noticeUID={notice_uid}",
    }


@pytest.mark.asyncio
async def test_list_emergency_processes_normalizes_deduplicates_and_excludes_false_positives() -> None:
    from govtech_api.main import create_app

    sismo_agua = _proc(
        "secop_ii:CO1.REQ.1001",
        base_price=250_000_000,
    )
    urgencia_caldas = _proc(
        "secop_ii:CO1.REQ.1002",
        entity="DIRECCIÓN TERRITORIAL DE SALUD DE CALDAS**",
        entity_nit="800111222",
        department="Caldas",
        city="Manizales",
        name="URGENCIA MANIFIESTA - DEMOLICIÓN Y ALBERGUE TEMPORAL",
        description="OBRAS DE DEMOLICIÓN DE INFRAESTRUCTURA COLAPSADA",
        unspsc_code="V1.72141500",
        base_price=150_000_000,
    )
    falso_positivo_hospital = _proc(
        "secop_ii:CO1.REQ.1003",
        entity="E.S.E. HOSPITAL DEPARTAMENTAL DE GUAVIARE",
        department="Guaviare",
        city="San José del Guaviare",
        name="SERVICIOS DE ENFERMERÍA EN TURNO DE URGENCIAS Y CONSULTA EXTERNA",
        description="APOYO ASISTENCIAL RUTINARIO EN EL SERVICIO DE EMERGENCIAS",
        modality_justification="Prestación de servicios profesionales",
        unspsc_code="V1.85101600",
        base_price=40_000_000,
    )
    previo_al_sismo = _proc(
        "secop_ii:CO1.REQ.1004",
        published_date="2026-07-20",
        base_price=900_000_000,
    )

    fake = FakeCromaGateway(
        processes_by_query={
            "sismo": [sismo_agua, previo_al_sismo],
            "urgencia manifiesta": [sismo_agua, urgencia_caldas],  # sismo_agua duplicado entre consultas
            "calamidad riesgo desastre": [falso_positivo_hospital],
        }
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        res = await client.get("/api/emergencia/procesos")

    assert res.status_code == 200
    body = res.json()

    assert body["resumen"]["total_procesos"] == 2
    assert body["resumen"]["monto_estimado_total_cop"] == 400_000_000
    assert body["resumen"]["confirmados"] == 1
    assert body["resumen"]["probables"] == 1

    items_by_id = {item["id"]: item for item in body["items"]}
    assert set(items_by_id.keys()) == {"secop_ii:CO1.REQ.1001", "secop_ii:CO1.REQ.1002"}

    item_agua = items_by_id["secop_ii:CO1.REQ.1001"]
    assert item_agua["entidad"]["nombre"] == "ALCALDÍA DE SAN JOSÉ DEL PALMAR"
    assert item_agua["clasificacion_emergencia"]["nivel"] == "CONFIRMADO"
    assert item_agua["clasificacion_emergencia"]["rubro_sugerido"]["id"] == "RUB-AGUA"
    assert len(item_agua["clasificacion_emergencia"]["evidencias"]) >= 2


@pytest.mark.asyncio
async def test_list_emergency_processes_filters_active_rubro_nivel_and_detects_sealed_bids() -> None:
    from govtech_api.main import create_app

    abierto_sellado = _proc(
        "secop_ii:CO1.REQ.2001",
        department="Chocó",
        name="CONSTRUCCIÓN DE PLANTA POTABILIZADORA TRAS EL SISMO DEL 10 DE AGOSTO",
        status="Publicado",
        bid_deadline="2026-12-20",
        unique_responding_providers=0,
        base_price=500_000_000,
    )
    en_evaluacion_aloj = _proc(
        "secop_ii:CO1.REQ.2002",
        department="Caldas",
        name="ALBERGUES TEMPORALES PARA DAMNIFICADOS DEL SISMO",
        unspsc_code="V1.72141500",
        status="Evaluación",
        bid_deadline="2026-12-01",
        unique_responding_providers=4,
        base_price=300_000_000,
    )
    borrador_inactivo = _proc(
        "secop_ii:CO1.REQ.2003",
        department="Chocó",
        name="SUMINISTRO DE AGUA POTABLE POR EL SISMO DEL 10 DE AGOSTO",
        status="Borrador",
        base_price=100_000_000,
    )

    fake = FakeCromaGateway(
        processes_by_query={
            "sismo": [abierto_sellado, en_evaluacion_aloj, borrador_inactivo],
        }
    )
    app = create_app(croma_gateway=fake, today=date(2026, 12, 12))

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        # Por defecto solo_activos=True excluye Borrador/Cancelado/Descartado
        res_activos = await client.get("/api/emergencia/procesos")
        assert res_activos.status_code == 200
        ids_activos = [it["id"] for it in res_activos.json()["items"]]
        assert ids_activos == ["secop_ii:CO1.REQ.2001", "secop_ii:CO1.REQ.2002"]
        assert (
            res_activos.json()["items"][0]["bidders_resumen"]["estado_sobres"]
            == "SOBRES_SELLADOS"
        )
        assert (
            res_activos.json()["items"][1]["bidders_resumen"]["estado_sobres"]
            == "OFERTAS_ABIERTAS"
        )

        # Filtro combinado por rubro_id y departamento
        res_agua = await client.get(
            "/api/emergencia/procesos",
            params={"rubro_id": "RUB-AGUA", "departamento": "Chocó"},
        )
        assert res_agua.status_code == 200
        body_agua = res_agua.json()
        assert body_agua["resumen"]["total_procesos"] == 1
        assert body_agua["items"][0]["id"] == "secop_ii:CO1.REQ.2001"

