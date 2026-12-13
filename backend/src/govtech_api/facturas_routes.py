from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Path, status

from govtech_api.api_errors import ejecutar_servicio
from govtech_api.facturas import FacturaService
from govtech_api.facturas_schemas import (
    CargarFacturaRequest,
    ConstanciaRecibidoDTO,
    FacturaDTO,
    RegistrarConstanciaRequest,
)


def create_facturas_router(resolve_service: Callable[[], FacturaService]) -> APIRouter:
    router = APIRouter(prefix="/api/facturas", tags=["Facturas · Verificación Externa y Duplicados"])

    @router.post(
        "",
        response_model=FacturaDTO,
        status_code=status.HTTP_201_CREATED,
        summary="Cargar una Factura sobre una Asignación existente",
    )
    async def cargar_factura(req: CargarFacturaRequest) -> FacturaDTO:
        with ejecutar_servicio():
            return await resolve_service().cargar_factura(req)

    @router.post(
        "/constancias-recibido",
        response_model=ConstanciaRecibidoDTO,
        status_code=status.HTTP_201_CREATED,
        summary="Registrar una Constancia de Recibido (total o parcial) para una Asignación",
    )
    def registrar_constancia(req: RegistrarConstanciaRequest) -> ConstanciaRecibidoDTO:
        with ejecutar_servicio():
            return resolve_service().registrar_constancia(req)

    @router.get(
        "/constancias-recibido/{constancia_id}",
        response_model=ConstanciaRecibidoDTO,
        summary="Consultar una Constancia de Recibido",
    )
    def obtener_constancia(
        constancia_id: Annotated[str, Path(description="Identificador de la Constancia de Recibido")],
    ) -> ConstanciaRecibidoDTO:
        with ejecutar_servicio():
            return resolve_service().obtener_constancia(constancia_id)

    @router.get(
        "/{factura_id}",
        response_model=FacturaDTO,
        summary="Consultar una Factura",
    )
    def obtener_factura(
        factura_id: Annotated[str, Path(description="Identificador de la Factura")],
    ) -> FacturaDTO:
        with ejecutar_servicio():
            return resolve_service().obtener_factura(factura_id)

    return router
