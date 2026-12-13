from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import date
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Query

from govtech_api.bidders_enrichment import obtener_detalle_proceso_y_bidders
from govtech_api.classifier import FECHA_SISMO, construir_listado_con_polars
from govtech_api.control_previo import ControlPrevioService
from govtech_api.control_previo_routes import create_control_previo_router
from govtech_api.croma_gateway import CromaGateway, CromaUpstreamError, HttpCromaGateway
from govtech_api.schemas import (
    DetalleProcesoBiddersResponse,
    ListadoProcesosEmergenciaResponse,
    NivelEmergencia,
)

CONSULTAS_SEMILLA_EMERGENCIA: tuple[str, ...] = (
    "sismo",
    "urgencia manifiesta",
    "calamidad riesgo desastre",
)


def create_app(
    croma_gateway: CromaGateway | None = None,
    today: date | None = None,
) -> FastAPI:
    gateway_holder: dict[str, CromaGateway] = {}
    if croma_gateway is not None:
        gateway_holder["instance"] = croma_gateway

    get_today: Callable[[], date] = (lambda: today) if today is not None else date.today

    def resolve_gateway() -> CromaGateway:
        if "instance" not in gateway_holder:
            gateway_holder["instance"] = HttpCromaGateway()
        return gateway_holder["instance"]

    service_holder: dict[str, ControlPrevioService] = {}

    def resolve_control_previo_service() -> ControlPrevioService:
        if "instance" not in service_holder:
            service_holder["instance"] = ControlPrevioService(
                croma_gateway=resolve_gateway(),
                today=get_today,
            )
        return service_holder["instance"]

    application = FastAPI(
        title="GovTech — Gasto de la Emergencia con Control Previo (API CROMA)",
        description=(
            "Backend sin base de datos que consume directamente la API de CROMA "
            "para clasificar procesos de contratación de la Emergencia con Polars "
            "y cruzar en relación 1:N cada proceso con sus bidders y control previo."
        ),
        version="0.1.0",
    )

    @application.get(
        "/api/emergencia/procesos",
        response_model=ListadoProcesosEmergenciaResponse,
        tags=["Emergencia · Procesos y Bidders"],
        summary="1. Listar y clasificar procesos de la Emergencia desde CROMA",
    )
    async def listar_procesos_emergencia(
        busqueda: Annotated[
            str | None,
            Query(
                description=(
                    "Texto libre opcional para consultar en CROMA. Si se omite, "
                    "ejecuta en paralelo las consultas semilla de emergencia."
                ),
                openapi_examples={
                    "por_defecto_emergencia": {
                        "summary": "Barrido automático de emergencia (por defecto)",
                        "value": None,
                    },
                    "sismo": {"summary": "Procesos que mencionan sismo", "value": "sismo"},
                    "urgencia_manifiesta": {
                        "summary": "Procesos por urgencia manifiesta",
                        "value": "urgencia manifiesta",
                    },
                },
            ),
        ] = None,
        nivel: Annotated[
            NivelEmergencia | None,
            Query(description="Filtrar por nivel clasificado (CONFIRMADO, PROBABLE, POR_CONFIRMAR)"),
        ] = None,
        rubro_id: Annotated[
            str | None,
            Query(
                description="Filtrar por Rubro PAE sugerido (ej. RUB-AGUA, RUB-ALOJ, RUB-SALUD, RUB-ALIM, RUB-PREV)"
            ),
        ] = None,
        departamento: Annotated[
            str | None,
            Query(description="Filtrar por departamento (ej. Chocó, Caldas, Tolima, Santander)"),
        ] = None,
        estado_proceso: Annotated[
            str | None,
            Query(description="Filtrar por estado en SECOP (ej. Evaluación, Publicado, Celebrado)"),
        ] = None,
        solo_activos: Annotated[
            bool,
            Query(description="Si es true, excluye procesos en Borrador, Cancelado, Terminado o Liquidado"),
        ] = True,
        limit: Annotated[
            int,
            Query(ge=1, le=100, description="Máximo de procesos a devolver"),
        ] = 30,
    ) -> ListadoProcesosEmergenciaResponse:
        gw = resolve_gateway()
        terminos = (busqueda.strip(),) if busqueda and busqueda.strip() else CONSULTAS_SEMILLA_EMERGENCIA

        try:
            respuestas = await asyncio.gather(
                *(
                    gw.search_processes(
                        query=termino,
                        from_date=FECHA_SISMO,
                        department=departamento or "",
                        status=estado_proceso or "",
                        per_page=40,
                    )
                    for termino in terminos
                )
            )
        except CromaUpstreamError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        as_of: str | None = None
        raw_rows = []
        for data in respuestas:
            if as_of is None and isinstance(data.get("as_of"), str):
                as_of = data["as_of"]
            results = data.get("results")
            if isinstance(results, list):
                raw_rows.extend(results)

        return construir_listado_con_polars(
            raw_rows,
            as_of=as_of,
            today=get_today(),
            solo_activos=solo_activos,
            nivel_filtro=nivel,
            rubro_id_filtro=rubro_id,
            departamento_filtro=departamento,
            estado_proceso_filtro=estado_proceso,
            limit=limit,
        )

    @application.get(
        "/api/emergencia/procesos/{proceso_id}",
        response_model=DetalleProcesoBiddersResponse,
        tags=["Emergencia · Procesos y Bidders"],
        summary="2. Detalle 1:N de un proceso con todos sus bidders y control previo en vivo",
    )
    async def detalle_proceso_con_bidders(
        proceso_id: Annotated[
            str,
            Path(
                description=(
                    "Identificador del proceso devuelto por CROMA (`<platform>:<process_id>`, "
                    "por ejemplo `secop_ii:CO1.REQ.11392754`)."
                ),
                openapi_examples={
                    "emergencia_mogotes_4_bidders": {
                        "summary": "Gestión del riesgo / emergencias en Evaluación (1 -> 4 bidders)",
                        "description": "Compra de dron para evaluación de amenazas y emergencias en Mogotes con 4 proponentes reales.",
                        "value": "secop_ii:CO1.REQ.11392754",
                    },
                    "manizales_licitacion_6_bidders": {
                        "summary": "Licitación pública en Evaluación en Caldas (1 -> 6 bidders)",
                        "description": "Proceso activo en Evaluación con 6 proponentes reales para probar cruce 1:N.",
                        "value": "secop_ii:CO1.REQ.11312845",
                    },
                    "bolivar_sobres_sellados": {
                        "summary": "Licitación en Publicado con sobres sellados (1 -> 0 bidders)",
                        "description": "Convocatoria abierta cuyo bid_deadline aún no vence (demuestra SOBRES_SELLADOS).",
                        "value": "secop_ii:CO1.REQ.11490150",
                    },
                },
            ),
        ],
        enriquecer_bidders: Annotated[
            bool,
            Query(description="Cruza cada bidder contra SECOP, sanciones, PEP y RUES en CROMA"),
        ] = True,
        incluir_rues_live: Annotated[
            bool,
            Query(description="Consulta RUES en vivo por NIT para validar fecha de constitución post-sismo y CIIU"),
        ] = True,
    ) -> DetalleProcesoBiddersResponse:
        gw = resolve_gateway()
        try:
            detalle = await obtener_detalle_proceso_y_bidders(
                proceso_id,
                gateway=gw,
                today=get_today(),
                enriquecer_bidders=enriquecer_bidders,
                incluir_rues_live=incluir_rues_live,
            )
        except CromaUpstreamError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        if detalle is None:
            raise HTTPException(
                status_code=404,
                detail=f"Proceso '{proceso_id}' no encontrado en CROMA SECOP.",
            )
        return detalle

    application.include_router(create_control_previo_router(resolve_control_previo_service))

    return application


app = create_app()

