from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Path, Query

from govtech_api.api_errors import ejecutar_servicio
from govtech_api.cuadre import CuadreService
from govtech_api.cuadre_schemas import (
    CuadreDTO,
    ExcepcionCuadreDTO,
    RegistrarExcepcionCuadreRequest,
    RubroCuadreResumenDTO,
)


def create_cuadre_router(resolve_service: Callable[[], CuadreService]) -> APIRouter:
    router = APIRouter(prefix="/api/cuadre", tags=["Cuadre Permanente · Autorización de Giro"])

    @router.get(
        "/rubros/{rubro_codigo}",
        response_model=RubroCuadreResumenDTO,
        summary="Cuadre por Rubro: estado en tiempo real de todas sus Asignaciones aprobadas",
    )
    def evaluar_cuadre_rubro(
        rubro_codigo: str,
        emergencia_id: Annotated[str, Query(description="Identificador de la Emergencia")],
    ) -> RubroCuadreResumenDTO:
        with ejecutar_servicio():
            return resolve_service().evaluar_cuadre_rubro(emergencia_id, rubro_codigo)

    @router.get(
        "/asignaciones/{asignacion_id}",
        response_model=CuadreDTO,
        summary="Cuadre Permanente de una Asignación, evaluado en vivo",
    )
    def evaluar_cuadre(
        asignacion_id: Annotated[str, Path(description="Identificador de la Asignación")],
    ) -> CuadreDTO:
        with ejecutar_servicio():
            return resolve_service().evaluar_cuadre(asignacion_id)

    @router.post(
        "/asignaciones/{asignacion_id}/excepcion",
        response_model=ExcepcionCuadreDTO,
        summary="Registrar una excepción a una Alerta Preventiva, aprobada por Actor y Coordinador",
    )
    def registrar_excepcion(
        asignacion_id: Annotated[str, Path(description="Identificador de la Asignación")],
        req: RegistrarExcepcionCuadreRequest,
    ) -> ExcepcionCuadreDTO:
        with ejecutar_servicio():
            return resolve_service().registrar_excepcion(asignacion_id, req)

    return router
