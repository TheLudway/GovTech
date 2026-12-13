from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Path, Query, status

from govtech_api.actores import ActorService
from govtech_api.actores_schemas import (
    ActorDTO,
    AprobarCompromisoRequest,
    BolsaTotalDTO,
    CargarCompromisoRequest,
    CompromisoPresupuestalDTO,
    RechazarCompromisoRequest,
    RegistrarActorRequest,
    RegistrarTasaCambioRequest,
    SaldoActorDTO,
)
from govtech_api.api_errors import ejecutar_servicio


def create_actores_router(resolve_service: Callable[[], ActorService]) -> APIRouter:
    router = APIRouter(prefix="/api/actores", tags=["Actores · Perfil y Compromiso Presupuestal"])

    @router.post(
        "",
        response_model=ActorDTO,
        status_code=status.HTTP_201_CREATED,
        summary="Registrar un Actor con su perfil institucional",
    )
    def registrar_actor(req: RegistrarActorRequest) -> ActorDTO:
        return resolve_service().registrar_actor(req)

    @router.get(
        "/bolsa-total",
        response_model=BolsaTotalDTO,
        summary="Consultar la Bolsa Total vigente de una Emergencia",
    )
    def obtener_bolsa_total(
        emergencia_id: Annotated[str, Query(description="Identificador de la Emergencia")],
    ) -> BolsaTotalDTO:
        return resolve_service().obtener_bolsa_total(emergencia_id)

    @router.get(
        "/{actor_id}",
        response_model=ActorDTO,
        summary="Consultar el perfil institucional de un Actor",
    )
    def obtener_actor(
        actor_id: Annotated[str, Path(description="Identificador del Actor")],
    ) -> ActorDTO:
        with ejecutar_servicio():
            return resolve_service().obtener_actor(actor_id)

    @router.get(
        "/{actor_id}/saldo",
        response_model=SaldoActorDTO,
        summary="Consultar el Saldo Disponible del Actor",
    )
    def obtener_saldo(
        actor_id: Annotated[str, Path(description="Identificador del Actor")],
    ) -> SaldoActorDTO:
        with ejecutar_servicio():
            return resolve_service().obtener_saldo_disponible(actor_id)

    @router.get(
        "/{actor_id}/compromisos",
        response_model=list[CompromisoPresupuestalDTO],
        summary="Listar los Compromisos Presupuestales de un Actor",
    )
    def listar_compromisos(
        actor_id: Annotated[str, Path(description="Identificador del Actor")],
    ) -> list[CompromisoPresupuestalDTO]:
        with ejecutar_servicio():
            return resolve_service().listar_compromisos_actor(actor_id)

    @router.post(
        "/{actor_id}/compromisos",
        response_model=CompromisoPresupuestalDTO,
        status_code=status.HTTP_201_CREATED,
        summary="Cargar un Compromiso Presupuestal de un Actor con su documento soporte",
    )
    def cargar_compromiso(
        actor_id: Annotated[str, Path(description="Identificador del Actor")],
        req: CargarCompromisoRequest,
    ) -> CompromisoPresupuestalDTO:
        with ejecutar_servicio():
            return resolve_service().cargar_compromiso(actor_id, req)

    @router.get(
        "/compromisos/{compromiso_id}",
        response_model=CompromisoPresupuestalDTO,
        summary="Consultar un Compromiso Presupuestal",
    )
    def obtener_compromiso(
        compromiso_id: Annotated[str, Path(description="Identificador del Compromiso")],
    ) -> CompromisoPresupuestalDTO:
        with ejecutar_servicio():
            return resolve_service().obtener_compromiso(compromiso_id)

    @router.post(
        "/compromisos/{compromiso_id}/registrar-tasa",
        response_model=CompromisoPresupuestalDTO,
        summary="Registrar la tasa oficial faltante de un Compromiso en moneda extranjera",
    )
    def registrar_tasa_cambio(
        compromiso_id: Annotated[str, Path(description="Identificador del Compromiso")],
        req: RegistrarTasaCambioRequest,
    ) -> CompromisoPresupuestalDTO:
        with ejecutar_servicio():
            return resolve_service().registrar_tasa_cambio(compromiso_id, req)

    @router.post(
        "/compromisos/{compromiso_id}/aprobar",
        response_model=CompromisoPresupuestalDTO,
        summary="Aprobar un Compromiso Presupuestal (requiere un usuario distinto de quien lo cargó)",
    )
    def aprobar_compromiso(
        compromiso_id: Annotated[str, Path(description="Identificador del Compromiso")],
        req: AprobarCompromisoRequest,
    ) -> CompromisoPresupuestalDTO:
        with ejecutar_servicio():
            return resolve_service().aprobar_compromiso(compromiso_id, req)

    @router.post(
        "/compromisos/{compromiso_id}/rechazar",
        response_model=CompromisoPresupuestalDTO,
        summary="Rechazar un Compromiso Presupuestal con motivo auditable",
    )
    def rechazar_compromiso(
        compromiso_id: Annotated[str, Path(description="Identificador del Compromiso")],
        req: RechazarCompromisoRequest,
    ) -> CompromisoPresupuestalDTO:
        with ejecutar_servicio():
            return resolve_service().rechazar_compromiso(compromiso_id, req)

    return router
