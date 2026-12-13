from __future__ import annotations

import json
from collections.abc import Callable
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field, JsonValue, field_validator

from govtech_api.bitacora import (
    BitacoraAuditable,
    BitacoraEntradaDTO,
    IntegridadBitacoraDTO,
    OrdenConsulta,
    OrigenEvento,
)

# Tipos que solo emite Control Previo. Nadie puede anexarlos desde fuera: así no se falsifica
# una verificación legal o una resolución humana a través del endpoint público.
TIPOS_CONTROL_PREVIO: frozenset[str] = frozenset(
    {
        "INICIO_VALIDACION_REGIMEN",
        "RESOLUCION_HUMANA_REGIMEN",
        "VERIFICACION_IDENTIDAD_Y_LEGAL",
        "VERIFICACION_LEGAL_BLOQUEADA_POR_REGIMEN",
        "EVALUACION_TRAYECTORIA_Y_SENALES",
        "RESOLUCION_HUMANA_VALIDACION",
        "REGISTRO_POLITICA_TOPE_INDIVIDUAL",
        "REGISTRO_ASIGNACION_ACUMULADA",
    }
)

MAX_DATOS_BYTES = 50_000


class PaginaBitacoraDTO(BaseModel):
    """Página de la Bitácora con la integridad de la cadena COMPLETA, no solo de la página."""

    total: int
    offset: int
    limit: int
    orden: OrdenConsulta
    integridad: IntegridadBitacoraDTO
    entradas: list[BitacoraEntradaDTO]


class AnexarEventoRequest(BaseModel):
    """Evento que anexa un módulo de la plataforma. La fecha y la huella las pone el servidor."""

    tipo_evento: str = Field(pattern=r"^[A-Z][A-Z0-9_]{2,59}$", description="Ej. RUBRO_MODIFICADO")
    responsable: str = Field(min_length=3, max_length=200, description="Usuario y perfil que realiza el cambio")
    resumen: str = Field(min_length=3, max_length=1000, description="Qué cambió, en una frase")
    motivo: str | None = Field(default=None, max_length=1000, description="Justificación del cambio")
    emergencia_id: str | None = Field(default=None, max_length=200)
    evidencia_ref: str = Field(default="", max_length=500, description="Referencia a la evidencia, si existe")
    datos: dict[str, JsonValue] | None = Field(default=None, description="Antes/después y detalle del evento")

    @field_validator("tipo_evento")
    @classmethod
    def no_reservado(cls, valor: str) -> str:
        if valor in TIPOS_CONTROL_PREVIO:
            raise ValueError(f"'{valor}' es un evento reservado de Control Previo y no se puede anexar desde fuera.")
        return valor

    @field_validator("responsable", "resumen")
    @classmethod
    def sin_espacios_vacios(cls, valor: str) -> str:
        limpio = valor.strip()
        if len(limpio) < 3:
            raise ValueError("Debe tener al menos 3 caracteres.")
        return limpio

    @field_validator("datos")
    @classmethod
    def datos_acotados(cls, valor: dict[str, JsonValue] | None) -> dict[str, JsonValue] | None:
        if valor is not None and len(json.dumps(valor, ensure_ascii=False).encode("utf-8")) > MAX_DATOS_BYTES:
            raise ValueError(f"'datos' no puede superar {MAX_DATOS_BYTES} bytes.")
        return valor


def create_bitacora_router(
    resolve_bitacora: Callable[[], BitacoraAuditable],
    ahora: Callable[[], str],
) -> APIRouter:
    router = APIRouter(prefix="/api/bitacora", tags=["Bitácora Auditable"])

    @router.get(
        "",
        response_model=PaginaBitacoraDTO,
        summary="Consultar la Bitácora Auditable unificada (filtrable y paginada) con su integridad",
    )
    def consultar_bitacora(
        tipo_evento: Annotated[
            list[str] | None,
            Query(description="Filtrar por uno o varios tipos de evento (repetir el parámetro)"),
        ] = None,
        origen: Annotated[
            OrigenEvento | None, Query(description="CONTROL_PREVIO o PLATAFORMA")
        ] = None,
        emergencia_id: Annotated[str | None, Query(description="Filtrar por emergencia")] = None,
        desde: Annotated[date | None, Query(description="Día inicial (inclusive), AAAA-MM-DD")] = None,
        hasta: Annotated[date | None, Query(description="Día final (inclusive), AAAA-MM-DD")] = None,
        offset: Annotated[int, Query(ge=0, description="Entradas a saltar")] = 0,
        limit: Annotated[int, Query(ge=1, le=500, description="Máximo de entradas por página")] = 100,
        orden: Annotated[OrdenConsulta, Query(description="desc = más recientes primero")] = "desc",
    ) -> PaginaBitacoraDTO:
        if desde and hasta and desde > hasta:
            raise HTTPException(status_code=422, detail="'desde' no puede ser posterior a 'hasta'.")
        bitacora = resolve_bitacora()
        total, entradas = bitacora.consultar(
            tipos_evento=tipo_evento,
            origen=origen,
            emergencia_id=emergencia_id,
            desde=desde,
            hasta=hasta,
            offset=offset,
            limit=limit,
            orden=orden,
        )
        return PaginaBitacoraDTO(
            total=total,
            offset=offset,
            limit=limit,
            orden=orden,
            integridad=bitacora.integridad(),
            entradas=entradas,
        )

    @router.get(
        "/integridad",
        response_model=IntegridadBitacoraDTO,
        summary="Recalcular la cadena de huellas y reportar la primera entrada alterada",
    )
    def verificar_integridad() -> IntegridadBitacoraDTO:
        return resolve_bitacora().integridad()

    @router.post(
        "/eventos",
        response_model=BitacoraEntradaDTO,
        status_code=status.HTTP_201_CREATED,
        summary="Anexar un evento de la plataforma a la Bitácora (solo anexado)",
    )
    def anexar_evento(req: AnexarEventoRequest) -> BitacoraEntradaDTO:
        return resolve_bitacora().registrar(
            fecha=ahora(),
            tipo_evento=req.tipo_evento,
            responsable=req.responsable,
            resumen=req.resumen,
            evidencia_ref=req.evidencia_ref,
            origen="PLATAFORMA",
            emergencia_id=req.emergencia_id.strip() if req.emergencia_id and req.emergencia_id.strip() else None,
            motivo=req.motivo.strip() if req.motivo and req.motivo.strip() else None,
            datos=req.datos,
        )

    return router
