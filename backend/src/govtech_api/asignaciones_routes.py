from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from govtech_api.api_errors import ejecutar_servicio
from govtech_api.asignaciones import AsignacionService, CupoInsuficienteError
from govtech_api.asignaciones_schemas import (
    AsignacionDTO,
    CancelarAsignacionRequest,
    SolicitarAsignacionRequest,
)


def create_asignaciones_router(resolve_service: Callable[[], AsignacionService]) -> APIRouter:
    router = APIRouter(prefix="/api/asignaciones", tags=["Asignaciones · Cupo, Saldo y Tope Individual"])

    @router.post(
        "",
        response_model=AsignacionDTO,
        status_code=status.HTTP_201_CREATED,
        summary="Solicitar una Asignación (Bloqueo Duro si falla Saldo, Validación, Cupo o Tope Individual)",
    )
    def solicitar_asignacion(req: SolicitarAsignacionRequest) -> AsignacionDTO:
        try:
            return resolve_service().solicitar_asignacion(req)
        except CupoInsuficienteError as exc:
            raise HTTPException(
                status_code=422,
                detail={
                    "mensaje": str(exc),
                    "rubro_codigo": exc.rubro_codigo,
                    "monto_solicitado": exc.monto_solicitado,
                    "cupo_disponible_cop": exc.cupo_disponible_cop,
                    "sugerencias_reasignacion": [s.model_dump() for s in exc.sugerencias_reasignacion],
                },
            ) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get(
        "/{asignacion_id}",
        response_model=AsignacionDTO,
        summary="Consultar una Asignación",
    )
    def obtener_asignacion(
        asignacion_id: Annotated[str, Path(description="Identificador de la Asignación")],
    ) -> AsignacionDTO:
        with ejecutar_servicio():
            return resolve_service().obtener_asignacion(asignacion_id)

    @router.post(
        "/{asignacion_id}/cancelar",
        response_model=AsignacionDTO,
        summary="Cancelar una Asignación aprobada, liberando saldo y cupo con motivo auditable",
    )
    def cancelar_asignacion(
        asignacion_id: Annotated[str, Path(description="Identificador de la Asignación")],
        req: CancelarAsignacionRequest,
    ) -> AsignacionDTO:
        with ejecutar_servicio():
            return resolve_service().cancelar_asignacion(asignacion_id, req)

    return router
