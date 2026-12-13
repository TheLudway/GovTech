from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from govtech_api.rubros_schemas import SugerenciaReasignacionDTO

EstadoAsignacion = Literal["APROBADA", "CANCELADA"]


class SolicitarAsignacionRequest(BaseModel):
    """Solicitud de un Actor para reservar recursos hacia un Proveedor validado."""

    emergencia_id: str = Field(min_length=3, max_length=200)
    actor_id: str = Field(min_length=3, max_length=50)
    validacion_id: str = Field(min_length=3, max_length=50, description="Validación de Proveedor vigente para este gasto")
    rubro_codigo: str = Field(min_length=3, max_length=50)
    municipio: str = Field(min_length=3, max_length=200)
    monto: int = Field(gt=0)
    proposito: str = Field(min_length=3, max_length=1000)
    responsable: str = Field(min_length=3, max_length=200)


class CancelarAsignacionRequest(BaseModel):
    """Cancelación de una Asignación aprobada, con motivo auditable (ADR-0003)."""

    motivo: str = Field(min_length=10, max_length=1000)
    responsable: str = Field(min_length=3, max_length=200)


class AsignacionDTO(BaseModel):
    """Reserva vinculante y aprobada de recursos de un Actor hacia un Proveedor validado."""

    asignacion_id: str
    emergencia_id: str
    actor_id: str
    proveedor_documento: str
    validacion_id: str
    rubro_codigo: str
    municipio: str
    monto: int
    proposito: str
    estado: EstadoAsignacion
    aprobada_por: str
    fecha_aprobacion: str
    cancelada_por: str | None = None
    fecha_cancelacion: str | None = None
    motivo_cancelacion: str | None = None
    bitacora_seqs: list[int] = Field(default_factory=list)


class CupoInsuficienteDTO(BaseModel):
    """Respuesta cuando una Asignación se bloquea por falta de Cupo Disponible del Rubro."""

    detalle: str
    rubro_codigo: str
    monto_solicitado: int
    cupo_disponible_cop: int
    sugerencias_reasignacion: list[SugerenciaReasignacionDTO]
