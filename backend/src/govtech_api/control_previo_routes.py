from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from govtech_api.bitacora import BitacoraEntradaDTO
from govtech_api.control_previo import ControlPrevioService
from govtech_api.control_previo_schemas import (
    CrearValidacionRequest,
    ResolverRegimenRequest,
    ValidacionProveedorDTO,
    VerificarLegalRequest,
)


def create_control_previo_router(
    resolve_service: Callable[[], ControlPrevioService],
) -> APIRouter:
    router = APIRouter(
        prefix="/api/control-previo",
        tags=["Control Previo · Régimen y Validación"],
    )

    @router.post(
        "/validaciones",
        response_model=ValidacionProveedorDTO,
        status_code=status.HTTP_201_CREATED,
        summary="Iniciar validación de proveedor capturando el Régimen Contractual Aplicable",
    )
    def iniciar_validacion(req: CrearValidacionRequest) -> ValidacionProveedorDTO:
        service = resolve_service()
        return service.iniciar_validacion(req)

    @router.post(
        "/validaciones/{validacion_id}/resolver-regimen",
        response_model=ValidacionProveedorDTO,
        summary="Resolver régimen contractual pendiente o contradictorio mediante Revisión Humana",
    )
    def resolver_regimen(
        validacion_id: Annotated[str, Path(description="Identificador de la validación")],
        req: ResolverRegimenRequest,
    ) -> ValidacionProveedorDTO:
        service = resolve_service()
        try:
            return service.resolver_regimen_humano(validacion_id, req)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post(
        "/validaciones/{validacion_id}/verificar-legal",
        response_model=ValidacionProveedorDTO,
        summary="Verificar identidad (RUES), RUP, falsedad documental e inhabilidades legales",
    )
    async def verificar_legal(
        validacion_id: Annotated[str, Path(description="Identificador de la validación")],
        req: VerificarLegalRequest,
    ) -> ValidacionProveedorDTO:
        service = resolve_service()
        try:
            return await service.verificar_identidad_y_requisitos_legales(validacion_id, req)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get(
        "/validaciones/{validacion_id}",
        response_model=ValidacionProveedorDTO,
        summary="Consultar estado actual de una validación de proveedor",
    )
    def obtener_validacion(
        validacion_id: Annotated[str, Path(description="Identificador de la validación")],
    ) -> ValidacionProveedorDTO:
        service = resolve_service()
        validacion = service.obtener_validacion(validacion_id)
        if validacion is None:
            raise HTTPException(
                status_code=404,
                detail=f"Validación '{validacion_id}' no encontrada.",
            )
        return validacion

    @router.get(
        "/bitacora",
        response_model=list[BitacoraEntradaDTO],
        summary="Consultar la Bitácora Auditable de solo anexado",
    )
    def obtener_bitacora() -> list[BitacoraEntradaDTO]:
        service = resolve_service()
        return service.obtener_bitacora()

    return router
