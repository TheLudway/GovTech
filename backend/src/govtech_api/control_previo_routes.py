from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Path, status

from govtech_api.bitacora import BitacoraEntradaDTO
from govtech_api.control_previo import ControlPrevioService
from govtech_api.control_previo_schemas import (
    AsignacionAcumuladaResponseDTO,
    CrearPoliticaTopeRequest,
    CrearValidacionRequest,
    EvaluarTrayectoriaRequest,
    PoliticaTopeIndividualDTO,
    RegistrarAsignacionProveedorRequest,
    ResolverRegimenRequest,
    ResolverRevisionHumanaRequest,
    ValidacionProveedorDTO,
    VerificarLegalRequest,
)


def requerir_coordinador(
    x_usuario_rol: Annotated[
        Literal["COORDINADOR", "ACTOR", "AUDITOR"],
        Header(
            description=(
                "Rol del usuario que invoca la operación exclusiva del Coordinador "
                "(COORDINADOR, ACTOR o AUDITOR)."
            ),
        ),
    ] = "COORDINADOR",
) -> None:
    if x_usuario_rol != "COORDINADOR":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el rol COORDINADOR puede ejecutar esta operación.",
        )


@contextmanager
def _ejecutar_servicio() -> Iterator[None]:
    try:
        yield
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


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
        dependencies=[Depends(requerir_coordinador)],
        summary="Resolver régimen contractual pendiente o contradictorio mediante Revisión Humana",
    )
    def resolver_regimen(
        validacion_id: Annotated[str, Path(description="Identificador de la validación")],
        req: ResolverRegimenRequest,
    ) -> ValidacionProveedorDTO:
        service = resolve_service()
        with _ejecutar_servicio():
            return service.resolver_regimen_humano(validacion_id, req)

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
        with _ejecutar_servicio():
            return await service.verificar_identidad_y_requisitos_legales(validacion_id, req)

    @router.post(
        "/politicas-tope",
        response_model=PoliticaTopeIndividualDTO,
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(requerir_coordinador)],
        summary="Registrar una versión prospectiva de política de Tope Individual y umbrales",
    )
    def registrar_politica_tope(req: CrearPoliticaTopeRequest) -> PoliticaTopeIndividualDTO:
        service = resolve_service()
        with _ejecutar_servicio():
            return service.registrar_politica_tope(req)

    @router.get(
        "/politicas-tope",
        response_model=list[PoliticaTopeIndividualDTO],
        summary="Listar políticas versionadas de Tope Individual",
    )
    def listar_politicas_tope() -> list[PoliticaTopeIndividualDTO]:
        service = resolve_service()
        return service.listar_politicas_tope()

    @router.post(
        "/asignaciones-acumuladas",
        response_model=AsignacionAcumuladaResponseDTO,
        status_code=status.HTTP_201_CREATED,
        summary="Registrar monto asignado acumulado a un Proveedor en una Emergencia",
    )
    def registrar_asignacion_acumulada(
        req: RegistrarAsignacionProveedorRequest,
    ) -> AsignacionAcumuladaResponseDTO:
        service = resolve_service()
        with _ejecutar_servicio():
            acumulado = service.registrar_asignacion_acumulada_emergencia(req)
        return AsignacionAcumuladaResponseDTO(
            emergencia_id=req.emergencia_id.strip(),
            proveedor_documento=req.proveedor_documento,
            acumulado_proveedor_emergencia_cop=acumulado,
        )

    @router.post(
        "/validaciones/{validacion_id}/evaluar-trayectoria",
        response_model=ValidacionProveedorDTO,
        summary="Evaluar trayectoria, SECOP/PEP y señales contextuales de riesgo del Proveedor",
    )
    async def evaluar_trayectoria(
        validacion_id: Annotated[str, Path(description="Identificador de la validación")],
        req: EvaluarTrayectoriaRequest,
    ) -> ValidacionProveedorDTO:
        service = resolve_service()
        with _ejecutar_servicio():
            return await service.evaluar_trayectoria_y_senales(validacion_id, req)

    @router.post(
        "/validaciones/{validacion_id}/resolver-revision-humana",
        response_model=ValidacionProveedorDTO,
        dependencies=[Depends(requerir_coordinador)],
        summary="Resolver Revisión Humana sobre trayectoria o señales contextuales de riesgo",
    )
    def resolver_revision_humana(
        validacion_id: Annotated[str, Path(description="Identificador de la validación")],
        req: ResolverRevisionHumanaRequest,
    ) -> ValidacionProveedorDTO:
        service = resolve_service()
        with _ejecutar_servicio():
            return service.resolver_revision_humana(validacion_id, req)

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
