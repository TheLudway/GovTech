from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Query, status

from govtech_api.api_errors import ejecutar_servicio
from govtech_api.rubros import RubroService
from govtech_api.rubros_schemas import (
    CrearRubroRequest,
    ReasignarRubroRequest,
    ResumenRubrosDTO,
    RubroDTO,
)


def create_rubros_router(resolve_service: Callable[[], RubroService]) -> APIRouter:
    router = APIRouter(prefix="/api/rubros", tags=["Rubros · Topes y Cupo Disponible"])

    @router.post(
        "",
        response_model=RubroDTO,
        status_code=status.HTTP_201_CREATED,
        summary="Asociar un Rubro con su porcentaje máximo de la Bolsa Total",
    )
    def crear_rubro(req: CrearRubroRequest) -> RubroDTO:
        with ejecutar_servicio():
            return resolve_service().crear_rubro(req)

    @router.get(
        "",
        response_model=list[RubroDTO],
        summary="Listar los Rubros de una Emergencia con su Tope y Cupo Disponible vigentes",
    )
    def listar_rubros(
        emergencia_id: Annotated[str, Query(description="Identificador de la Emergencia")],
    ) -> list[RubroDTO]:
        return resolve_service().listar_rubros(emergencia_id)

    @router.get(
        "/resumen",
        response_model=ResumenRubrosDTO,
        summary="Resumen de la distribución de porcentajes de una Emergencia",
    )
    def obtener_resumen(
        emergencia_id: Annotated[str, Query(description="Identificador de la Emergencia")],
    ) -> ResumenRubrosDTO:
        return resolve_service().obtener_resumen(emergencia_id)

    @router.post(
        "/reasignar",
        response_model=list[RubroDTO],
        summary="Mover puntos porcentuales entre Rubros, o desde/hacia la reserva, con motivo auditable",
    )
    def reasignar(
        emergencia_id: Annotated[str, Query(description="Identificador de la Emergencia")],
        req: ReasignarRubroRequest,
    ) -> list[RubroDTO]:
        with ejecutar_servicio():
            return resolve_service().reasignar(emergencia_id, req)

    @router.get(
        "/{codigo}",
        response_model=RubroDTO,
        summary="Consultar un Rubro con su Tope y Cupo Disponible vigentes",
    )
    def obtener_rubro(
        codigo: str,
        emergencia_id: Annotated[str, Query(description="Identificador de la Emergencia")],
    ) -> RubroDTO:
        with ejecutar_servicio():
            return resolve_service().obtener_rubro(emergencia_id, codigo)

    return router
